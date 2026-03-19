def run_predict(image_path: Path) -> tuple[str, float, str]:
    cmd = [
        sys.executable,
        "predict.py",
        "--image",
        str(image_path),
        "--artifacts",
        str(ARTIFACTS_DIR),
        "--backbone",
        BACKBONE,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    out = (p.stdout or "") + "\n" + (p.stderr or "")
    m = PRED_RE.search(out)
    if not m:
        raise RuntimeError(f"Could not parse prediction output.\n\nCommand: {' '.join(cmd)}\n\nOutput:\n{out}")
    return m.group(1), float(m.group(2)), out.strip()


def save_upload_bytes(upload_bytes: bytes, original_name: str | None) -> Path:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    ext = ".jpg"
    if original_name:
        e = os.path.splitext(original_name)[1].lower()
        if e in [".jpg", ".jpeg", ".png", ".webp"]:
            ext = e
    out = UPLOADS_DIR / f"{ts}{ext}"
    out.write_bytes(upload_bytes)
    return out


def scans_to_csv(scans: list[dict]) -> str:
    def esc(s):
        s = "" if s is None else str(s)
        if any(ch in s for ch in [",", '"', "\n", "\r"]):
            s = '"' + s.replace('"', '""') + '"'
        return s

    header = ["created_at", "predicted_class", "confidence", "bin_text", "theme", "image_path"]
    lines = [",".join(header)]
    for s in scans:
        lines.append(
            ",".join(
                [
                    esc(s.get("created_at", "")),
                    esc(s.get("predicted_class", "")),
                    esc(f"{float(s.get('confidence', 0.0)):.6f}"),
                    esc(s.get("bin_text", "")),
                    esc(s.get("theme", "")),
                    esc(s.get("image_path", "")),
                ]
            )
        )
    return "\n".join(lines) + "\n"


st.set_page_config(page_title=APP_TITLE, layout="centered")
db.init_db()

st.session_state.setdefault("user_id", None)
st.session_state.setdefault("username", None)
st.session_state.setdefault("recent", [])

with st.sidebar:
    st.header("Settings")
    theme_key = st.selectbox("Theme", options=list(THEMES.keys()), format_func=lambda k: THEMES[k].name, index=0)
    theme = THEMES[theme_key]
    apply_theme(theme)

    st.divider()
    st.subheader("Login")
    username = st.text_input("Username", value=st.session_state.username or "")
    pin = st.text_input("PIN", type="password")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Sign in / Create", width="stretch"):
            user_id = db.get_or_create_user(username, pin)
            st.session_state.user_id = user_id
            st.session_state.username = username.strip().lower()
            st.success(f"Signed in as {st.session_state.username}")
    with c2:
        if st.button("Sign out", width="stretch"):
            st.session_state.user_id = None
            st.session_state.username = None
            st.session_state.recent = []
            st.rerun()

st.title(APP_TITLE)
st.caption("Scan trash, get a bin recommendation, and save your history.")

tab_scan, tab_history = st.tabs(["Scan", "History"])

with tab_scan:
    cam = st.camera_input("Camera")
    upl = st.file_uploader("...or upload an image", type=["jpg", "jpeg", "png", "webp"])
    img_in = cam or upl

    if img_in is not None:
        st.image(img_in, caption="Input", width="stretch")
        saved_image_path = save_upload_bytes(img_in.getvalue(), getattr(img_in, "name", None))
        pred, conf, raw = run_predict(saved_image_path)
        bin_text = BIN_TEXT.get(pred, "Unknown")

        item = {
            "created_at": datetime.utcnow().isoformat(),
            "image_path": str(saved_image_path),
            "predicted_class": pred,
            "confidence": conf,
            "bin_text": bin_text,
            "theme": theme.key,
        }
        st.session_state.recent.insert(0, item)
        st.session_state.recent = st.session_state.recent[:5]

        if st.session_state.user_id is not None:
            db.save_scan(st.session_state.user_id, str(saved_image_path), pred, conf, bin_text, theme.key)

        st.markdown(f"## {bin_text}")
        st.write({"predicted_class": pred, "confidence": conf})

        with st.expander("Raw model output"):
            st.code(raw)

with tab_history:
    st.subheader("Recent (this session)")
    if not st.session_state.recent:
        st.info("No scans yet.")
    else:
        for h in st.session_state.recent:
            st.markdown(f"- `{h['created_at']}` — `{h['predicted_class']}` — `{h['confidence']:.4f}` — {h['bin_text']}")

    st.divider()
    st.subheader("Saved (your account)")
    if st.session_state.user_id is None:
        st.info("Sign in to see saved history + download CSV.")
    else:
        scans = db.list_scans(st.session_state.user_id, limit=200)

        all_classes = sorted({s["predicted_class"] for s in scans}) if scans else []
        cls_filter = st.selectbox("Class filter", options=["(all)"] + all_classes, index=0)
        min_conf = st.slider("Min confidence", 0.0, 1.0, 0.0, 0.05)

        filtered = [
            s
            for s in scans
            if (cls_filter == "(all)" or s["predicted_class"] == cls_filter)
            and float(s["confidence"]) >= float(min_conf)
        ]

        st.download_button(
            "Download CSV (filtered)",
            data=scans_to_csv(filtered).encode("utf-8"),
            file_name=f"ecosentinel_scans_{st.session_state.username}.csv",
            mime="text/csv",
            width="stretch",
        )

        st.caption(f"Showing {len(filtered)} of {len(scans)} saved scans.")
        for s in filtered[:80]:
            st.markdown(f"- `{s['created_at']}` — `{s['predicted_class']}` — `{s['confidence']:.4f}` — {s['bin_text']}")
        if len(filtered) > 80:
            st.info("Showing first 80. Use CSV download for all.")