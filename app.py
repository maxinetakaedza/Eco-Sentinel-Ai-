import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import streamlit as st
import random


import db

APP_TITLE = "EcoSentinel"
ARTIFACTS_DIR = Path("artifacts")
BACKBONE = "mobilenet_v2"
UPLOADS_DIR = Path("user_uploads")

PRED_RE = re.compile(r"predicted_class=(\w+)\s+confidence=([0-9.]+)")

BIN_TEXT = {
    "cardboard": "Recycle: Cardboard",
    "glass": "Recycle: Glass",
    "metal": "Recycle: Metal",
    "paper": "Recycle: Paper",
    "plastic": "Recycle: Plastic",
    "trash": "Trash / Landfill",
}


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    bg: str
    panel: str
    text: str
    muted: str
    accent: str
    accent2: str


THEMES: dict[str, Theme] = {
    "eco": Theme("eco", "Eco", "#0b1f16", "#123526", "#f7f5ef", "#e8f5ee", "#7bd389", "#2e7d32"),
    "ocean": Theme("ocean", "Ocean", "#061826", "#0b2b3a", "#f7fbff", "#e3f2fd", "#4db6ff", "#1976d2"),
"kids": Theme("kids", "EcoSentinel Kids", "#21202e", "#292843", "#FFF7E6", "#FFD600", "#FFB300", "#4CAF50"),
   }

# Eco‑Pet sprite sheets (no cropping/modifying; we switch sheets based on mood)
PET_SHEETS = {
    "idle": "assets/Mushroom-Idle.png",
    "happy": "assets/Mushroom-Run.png",
    "sad": "assets/Mushroom-Hit.png",
    "wow": "assets/Mushroom-Attack.png",
    "dead": "assets/Mushroom-Die.png",
    "stun": "assets/Mushroom-Stun.png",
}


def apply_theme(t: Theme):
    st.markdown(
        f"""
<style>
:root {{
  --eco-font: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Arial, "Noto Sans", "Liberation Sans", sans-serif;
}}

html, body, [class*="css"] {{
  font-family: var(--eco-font) !important;
  font-weight: 520 !important;
}}

.stApp {{ background: {t.bg}; color: {t.text}; }}

.stMarkdown, .stText, .stCaption, p, li, label, span {{
  color: {t.text} !important;
}}

small, .eco-muted {{
  color: {t.muted} !important;
  font-weight: 550 !important;
}}

div[data-testid="stTextInput"] label,
div[data-testid="stFileUploader"] label,
div[data-testid="stSelectbox"] label,
div[data-testid="stSlider"] label {{
  color: {t.text} !important;
  font-weight: 750 !important;
}}

input, textarea {{ color: {t.text} !important; caret-color: {t.text} !important; }}

section[data-testid="stSidebar"] {{ background: {t.panel}; }}

button[data-baseweb="tab"] {{ color: {t.text} !important; font-weight: 850 !important; }}

.eco-card {{
  background: {t.panel};
  border: 1px solid rgba(255,255,255,0.16);
  border-radius: 14px;
  padding: 16px 16px;
}}

.eco-title {{ font-size: 20px; font-weight: 850; }}
.eco-muted {{ color: {t.muted} !important; }}
.eco-pill {{
  display: inline-block;
  padding: 6px 10px;
  border-radius: 999px;
  background: rgba(255,255,255,0.10);
  border: 1px solid rgba(255,255,255,0.16);
  color: {t.text} !important;
  font-weight: 750 !important;
}}
</style>
        """,
        unsafe_allow_html=True,
    )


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
st.session_state.setdefault("pet_xp", 0)
st.session_state.setdefault("pet_level", 1)
st.session_state.setdefault("pet_mood", "idle")  # idle|happy|sad|wow|dead|stun

with st.sidebar:
    st.header("Settings")
    theme_key = st.selectbox("Theme", options=list(THEMES.keys()), format_func=lambda k: THEMES[k].name, index=0)
    theme = THEMES[theme_key]
    apply_theme(theme)
    st.divider()
    st.subheader("Eco‑Pet")

    lvl = int(st.session_state.pet_level)
    xp = int(st.session_state.pet_xp)
    next_at = lvl * 100
    progress = min(1.0, (xp - (lvl - 1) * 100) / 100.0) if xp >= (lvl - 1) * 100 else 0.0

    st.caption(f"Mood: {st.session_state.pet_mood}")
    st.progress(progress, text=f"Level {lvl} • XP {xp}/{next_at}")

    pet_path = PET_SHEETS.get(st.session_state.pet_mood, PET_SHEETS["idle"])
    pet_slot = st.empty()
    pet_slot.image(pet_path, width="stretch")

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

        # --- Eco‑Pet progression (v1) ---
        old_level = int(st.session_state.pet_level)

        st.session_state.pet_xp += 10
        st.session_state.pet_level = 1 + (st.session_state.pet_xp // 100)

        if st.session_state.pet_level > old_level:
            st.balloons()
            st.success(f"LEVEL UP! Your pet is now Level {st.session_state.pet_level}")
        if conf >= 0.85:
            st.session_state.pet_mood = "wow"
        elif conf >= 0.70:
            st.session_state.pet_mood = "happy"
        else:
            st.session_state.pet_mood = "sad"

            st.success(
            f"Pet updated: mood={st.session_state.pet_mood}, "
            f"xp={st.session_state.pet_xp}, level={st.session_state.pet_level}, conf={conf:.3f}"
        )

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
            db.save_scan(
                st.session_state.user_id,
                str(saved_image_path),
                pred,
                conf,
                bin_text,
                theme.key,
            )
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

        all_classes = sorted({s['predicted_class'] for s in scans}) if scans else []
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

st.header("Carbon Footprint & Recycling Calculator")

st.markdown("**Estimate your environmental impact and see your recycling's positive effect!**")

# --- Electricity ---
kwh_month = st.number_input("Monthly electricity use (kWh)", min_value=0.0, value=200.0, step=10.0)

# --- Car travel ---
miles_per_week = st.number_input("Miles driven per week", min_value=0.0, value=100.0, step=1.0)
mpg = st.number_input("Car fuel economy (mpg)", min_value=5.0, value=27.0, step=1.0)

# --- Trash ---
bags_per_week = st.number_input("Trash bags thrown away per week", min_value=0.0, value=2.0, step=1.0)

# --- Recycling section ---
st.markdown("### Recycling per week")
recycle_plastic_kg = st.number_input("Plastic recycled (kg)", min_value=0.0, value=0.5, step=0.1)
recycle_aluminum_kg = st.number_input("Aluminum recycled (kg)", min_value=0.0, value=0.2, step=0.1)
recycle_paper_kg = st.number_input("Paper/Cardboard recycled (kg)", min_value=0.0, value=0.7, step=0.1)
recycle_glass_kg = st.number_input("Glass recycled (kg)", min_value=0.0, value=0.5, step=0.1)

# --- Emission factors ---
EF_ELECTRIC = 0.386        # kg CO2e / kWh
EF_GASOLINE = 8.887        # kg CO2e / gallon
BAG_WEIGHT_KG = 9.07       # 1 bag ≈ 20 lbs ≈ 9.07 kg
EF_WASTE = 0.45            # kg CO2e / kg waste

# Recycling savings per kg
SAVE_PLASTIC = 2.0
SAVE_ALUMINUM = 10.0
SAVE_PAPER = 1.7
SAVE_GLASS = 0.3

# --- Calculations ---

# Electricity emissions (monthly)
electric_kg = kwh_month * EF_ELECTRIC

# Car emissions
miles_month = miles_per_week * 52 / 12
car_kg = (miles_month / mpg) * EF_GASOLINE if mpg > 0 else 0

# Trash emissions
waste_kg = bags_per_week * BAG_WEIGHT_KG * 52 / 12
trash_emissions = waste_kg * EF_WASTE

# Recycling savings
recycling_saving = (
    recycle_plastic_kg * SAVE_PLASTIC +
    recycle_aluminum_kg * SAVE_ALUMINUM +
    recycle_paper_kg * SAVE_PAPER +
    recycle_glass_kg * SAVE_GLASS
) * 52 / 12  # per month

# Adjust trash emissions for recycling
net_trash_emissions = max(trash_emissions - recycling_saving, 0)

# Totals
total_month_kg = electric_kg + car_kg + net_trash_emissions
total_year_tons = (total_month_kg * 12) / 1000  # kg → metric tons

# --- Output ---
st.subheader("Your Results")

st.markdown(f"**Monthly total:** `{total_month_kg:,.0f}` kg CO₂e")
st.markdown(f"**Yearly total:** `{total_year_tons:.2f}` metric tons CO₂e")
st.markdown("#### Monthly breakdown:")
st.markdown(f"- 🔌 Electricity: `{electric_kg:,.0f}` kg")
st.markdown(f"- 🚗 Car: `{car_kg:,.0f}` kg")
st.markdown(f"- 🗑️ Trash (after recycling): `{net_trash_emissions:,.0f}` kg")
st.markdown(f"- ♻️ **CO₂ saved by recycling:** `{recycling_saving:,.1f}` kg/month")

if st.button("See climate tips!"):
    st.info(
        "Recycling aluminum and plastic saves the most CO₂! Try reducing driving and electricity use for a bigger impact. Every small action counts."
    )
if theme_key == "kids":
    # 1. Faded, animated emoji background wallpaper
    st.markdown(
        """
        <style>
        body, .stApp {
            background: #21202e !important;
            position: relative;
            overflow-x: hidden;
        }
        .eco-emoji-bg {
            position: fixed;
            z-index: 0;
            inset: 0;
            pointer-events: none;
        }
        .eco-emoji-bg span {
            position: absolute;
            opacity: 0.07;
            font-size: 5em;
            user-select: none;
            animation: eco-emoji-float 18s linear infinite;
        }
        @keyframes eco-emoji-float {
            0% { transform: translateY(40vh) scale(1);}
            100% { transform: translateY(-60vh) scale(1.15);}
        }
        /* Floating emoji foreground animation */
        .floating-emoji {
            position:fixed;
            font-size:2.5em;
            z-index:9999;
            pointer-events:none;
            animation: floatUp 4s infinite linear;
        }
        @keyframes floatUp {
            0%   { transform: translateY(0) scale(1);}
            60%  { transform: translateY(-110px) scale(1.1);}
            100% { transform: translateY(-200px) scale(1);}
        }
        </style>
        <div class="eco-emoji-bg">
            <span style="top:21%; left:7%;">♻️</span>
            <span style="top:45%; left:33%;">🌱</span>
            <span style="top:67%; left:80%;">🦸‍♂️</span>
            <span style="top:35%; left:70%;">😊</span>
            <span style="top:82%; left:14%;">🏆</span>
            <span style="top:11%; left:62%;">🌏</span>
            <span style="top:61%; left:51%;">🦸‍♀️</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. Floating foreground emojis
    floating_emojis = ["♻️", "🌱", "🦸‍♂️", "✨", "😊", "🦸‍♀️", "🏆", "🌏"]
    for _ in range(6):
        left = random.randint(5, 90)
        top = random.randint(70, 90)  # Start from lower part of the screen!
        emoji = random.choice(floating_emojis)
        st.markdown(f"""
        <div class='floating-emoji' style='left:{left}vw; top:{top}vh;'>{emoji}</div>
        """, unsafe_allow_html=True)

    # 3. Kid encouragement message
    messages = [
        "Wow! Every bottle you recycle helps save the Earth! 🎉",
        "You’re an Eco Superhero! 🦸‍♂️ Keep it up!",
        "Recycling is awesome—and so are you! 😎♻️",
        "High five for helping the planet! ✋🌍",
        "Eco Hero Status: Unlocked! 🌱🏆"
    ]
    st.success(random.choice(messages))