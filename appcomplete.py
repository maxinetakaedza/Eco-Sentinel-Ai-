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

# --- Auth flow ---
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

def login(username, pin):
    user_id = db.get_or_create_user(username, pin)
    st.session_state.user_id = user_id
    st.session_state.username = username.strip().lower()
    st.session_state.logged_in = True
def logout():
    st.session_state.logged_in = False
    st.session_state.user_id = None
    st.session_state.username = None
    st.session_state.recent = []
    st.session_state.pet_xp = 0
    st.session_state.pet_level = 1
    st.session_state.pet_mood = "idle"

if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "username" not in st.session_state:
    st.session_state.username = None
if "recent" not in st.session_state:
    st.session_state.recent = []
if "pet_xp" not in st.session_state:
    st.session_state.pet_xp = 0
if "pet_level" not in st.session_state:
    st.session_state.pet_level = 1
if "pet_mood" not in st.session_state:
    st.session_state.pet_mood = "idle"  # idle|happy|sad|wow|dead|stun

# ---- User Login page ----
if not st.session_state.logged_in:
    st.markdown("""
        <style>
        .login-bg {
            background: linear-gradient(120deg, #e8f5ee 60%, #f6ffec 100%);
            padding: 1.5rem 1rem 2rem 1rem;
            border-radius: 1.7rem;
            max-width: 500px;
            margin: 2rem auto 1rem auto;
            box-shadow: 0 8px 32px 0 #95ffc1a0;
        }
        .eco-title-main {
            font-family: 'Montserrat', Verdana, Geneva, sans-serif;
            font-size: 2.3rem;
            color:#228B22;
            font-weight:900;
            text-align: center;
            text-shadow: 0 2px 12px #cafdce;
        }
        .eco-desc {
            color: #23441d;
            text-align: center;
            font-size: 1.08rem;
        }
        </style>
        <div class='login-bg'>
    """, unsafe_allow_html=True)
    st.image("assets/loginpage1.jpg", width=90)
    cc1 = st.columns(3)
    cc1[0].image("assets/loginpage2.jpg", width=85)
    cc1[1].image("assets/loginpage3.jpg", width=60)
    cc1[2].image("assets/loginpage4.jpg", width=85)
    cc2 = st.columns([1,1])
    cc2[0].image("assets/loginpage5.png", width=95)
    cc2[1].image("assets/loginpage6.jpg", width=95)

    st.markdown("<div class='eco-title-main'>EcoSentinel</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='eco-desc'>Protect the Earth with every scan: Sign in, start sorting, and make a difference! 🌱🌍</div>",
        unsafe_allow_html=True
    )
    st.write("")

    username = st.text_input("Username", value=st.session_state.username or "")
    pin = st.text_input("PIN", type="password")
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Sign In / Create"):
            try:
                user_id = db.authenticate(username, pin)
                if user_id:
                    st.session_state.user_id = user_id
                    st.session_state.username = username
                    st.session_state.logged_in = True
                    st.success(f"Signed in as {username}")
                    st.experimental_rerun()
                else:
                    with db._connect() as con:
                        row = con.execute("SELECT id FROM users WHERE username = ?", (username.strip().lower(),)).fetchone()
                    if row:
                        st.error("Incorrect PIN for this username.")
                    else:
                        user_id = db.create_user(username, pin)
                        st.session_state.user_id = user_id
                        st.session_state.username = username
                        st.session_state.logged_in = True
                        st.success("Account created and signed in!")
                        st.experimental_rerun()
            except Exception as e:
                st.error(f"Login failed: {e}")

    with col2:
        if st.button("Sign Out"):
            logout()
            st.experimental_rerun()
    st.write("</div>", unsafe_allow_html=True)
    st.stop()

# -- Sidebar Navigation --
with st.sidebar:
    st.header("Settings")
    theme_key = st.selectbox(
        "Theme", options=list(THEMES.keys()), format_func=lambda k: THEMES[k].name)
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
    st.image(pet_path, width=80)

    st.divider()
    st.subheader("Navigation")
    page = st.radio(
        "Go to",
        options=["Camera", "Calculator", "History", "EcoPet/Game", "Eco Places & Events"],
        label_visibility="collapsed",
        index=0
    )
    st.divider()
    if st.button("Sign Out"):
        logout()
        st.experimental_rerun()
# -- Main Page Content --
# --- Camera PAGE ---
if page == "Camera":
    st.title(APP_TITLE)
    st.caption("Scan trash, get a bin recommendation, and save your history.")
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

# --- Calculator PAGE ---
elif page == "Calculator":
    st.header("Carbon Footprint & Recycling Calculator")
    st.markdown("**Estimate your environmental impact and see your recycling's positive effect!**")
    kwh_month = st.number_input("Monthly electricity use (kWh)", min_value=0.0, value=200.0, step=10.0)
    miles_per_week = st.number_input("Miles driven per week", min_value=0.0, value=100.0, step=1.0)
    mpg = st.number_input("Car fuel economy (mpg)", min_value=5.0, value=27.0, step=1.0)
    bags_per_week = st.number_input("Trash bags thrown away per week", min_value=0.0, value=2.0, step=1.0)
    st.markdown("### Recycling per week")
    recycle_plastic_kg = st.number_input("Plastic recycled (kg)", min_value=0.0, value=0.5, step=0.1)
    recycle_aluminum_kg = st.number_input("Aluminum recycled (kg)", min_value=0.0, value=0.2, step=0.1)
    recycle_paper_kg = st.number_input("Paper/Cardboard recycled (kg)", min_value=0.0, value=0.7, step=0.1)
    recycle_glass_kg = st.number_input("Glass recycled (kg)", min_value=0.0, value=0.5, step=0.1)
    EF_ELECTRIC = 0.386
    EF_GASOLINE = 8.887
    BAG_WEIGHT_KG = 9.07
    EF_WASTE = 0.45
    SAVE_PLASTIC = 2.0
    SAVE_ALUMINUM = 10.0
    SAVE_PAPER = 1.7
    SAVE_GLASS = 0.3
    electric_kg = kwh_month * EF_ELECTRIC
    miles_month = miles_per_week * 52 / 12
    car_kg = (miles_month / mpg) * EF_GASOLINE if mpg > 0 else 0
    waste_kg = bags_per_week * BAG_WEIGHT_KG * 52 / 12
    trash_emissions = waste_kg * EF_WASTE
    recycling_saving = (
        recycle_plastic_kg * SAVE_PLASTIC +
        recycle_aluminum_kg * SAVE_ALUMINUM +
        recycle_paper_kg * SAVE_PAPER +
        recycle_glass_kg * SAVE_GLASS
    ) * 52 / 12
    net_trash_emissions = max(trash_emissions - recycling_saving, 0)
    total_month_kg = electric_kg + car_kg + net_trash_emissions
    total_year_tons = (total_month_kg * 12) / 1000
    st.subheader("Your Results")
    st.markdown(f"**Monthly total:** `{total_month_kg:,.0f}` kg CO₂e")
    st.markdown(f"**Yearly total:** `{total_year_tons:.2f}` metric tons CO₂e")
    st.markdown(f"- 🔌 Electricity: `{electric_kg:,.0f}` kg")
    st.markdown(f"- 🚗 Car: `{car_kg:,.0f}` kg")
    st.markdown(f"- 🗑️ Trash (after recycling): `{net_trash_emissions:,.0f}` kg")
    st.markdown(f"- ♻️ **CO₂ saved by recycling:** `{recycling_saving:,.1f}` kg/month")
    if st.button("See climate tips!"):
        st.info(
            "Recycling aluminum and plastic saves the most CO₂! Try reducing driving and electricity use for a bigger impact. Every small action counts."
        )

# --- History PAGE ---
elif page == "History":
    st.header("Recent (this session)")
    if not st.session_state.recent:
        st.info("No scans yet.")
    else:
        for h in st.session_state.recent:
            st.markdown(f"- `{h['created_at']}` — `{h['predicted_class']}` — `{h['confidence']:.4f}` — {h['bin_text']}")
    st.divider()
    st.header("Saved (your account)")
    if st.session_state.user_id is None:
        st.info("Sign in to see saved history + download CSV.")
    else:
        scans = db.list_scans(st.session_state.user_id, limit=200)
        all_classes = sorted({s['predicted_class'] for s in scans}) if scans else []
        cls_filter = st.selectbox("Class filter", options=["(all)"] + all_classes, index=0)
        min_conf = st.slider("Min confidence", 0.0, 1.0, 0.0, 0.05)
        filtered = [
            s for s in scans if (cls_filter == "(all)" or s["predicted_class"] == cls_filter)
            and float(s["confidence"]) >= float(min_conf)
        ]
        st.download_button(
            "Download CSV (filtered)",
            data=scans_to_csv(filtered).encode("utf-8"),
            file_name=f"ecosentinel_scans_{st.session_state.username}.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption(f"Showing {len(filtered)} of {len(scans)} saved scans.")
        for s in filtered[:80]:
            st.markdown(f"- `{s['created_at']}` — `{s['predicted_class']}` — `{s['confidence']:.4f}` — {s['bin_text']}")
        if len(filtered) > 80:
            st.info("Showing first 80. Use CSV download for all.")

# --- EcoPet/Game PAGE ---
elif page == "EcoPet/Game":
    st.header("EcoPet Companion & Game Area")
    st.image(PET_SHEETS.get(st.session_state.pet_mood, PET_SHEETS["idle"]), width=200)
    st.markdown(f"**Pet Level:** `{st.session_state.pet_level}`  \n**XP:** `{st.session_state.pet_xp}`  \n**Mood:** `{st.session_state.pet_mood}`")
    st.info("The EcoPet gets happier as you recycle and scan items!")

# --- Eco Places & Events PAGE ---
elif page == "Eco Places & Events":
    st.header("🌍 Green Places & Upcoming Environmental Events")

    # --- Sample Data ---
    PLACES = [
        {
            "name": "Green Earth Café",
            "type": "Cafe",
            "desc": "Organic, local produce. Plastic-free.",
            "lat": -17.8254,
            "lon": 31.0335,
            "address": "123 Eco St, Harare",
            "website": "https://greenearth.example.com"
        },
        {
            "name": "Mbare Recycling Centre",
            "type": "Recycling",
            "desc": "Drop off paper, glass, and plastics.",
            "lat": -17.8846,
            "lon": 31.0368,
            "address": "45 Green Rd, Harare",
            "website": ""
        },
        {
            "name": "Nyanga National Park",
            "type": "Park",
            "desc": "Wildlife, hiking, and nature education.",
            "lat": -18.2981,
            "lon": 32.7444,
            "address": "Nyanga, Manicaland, Zimbabwe",
            "website": "https://parkszim.org"
        },
    ]

    EVENTS = [
        {
            "title": "Community Cleanup",
            "date": "2026-03-22",
            "time": "09:00",
            "desc": "Join us to clean the Mukuvisi River.",
            "lat": -17.8580,
            "lon": 31.0605,
            "address": "Mukuvisi River Bridge, Harare"
        },
        {
            "title": "Earth Day Fair",
            "date": "2026-04-22",
            "time": "10:00",
            "desc": "Workshops, stalls, and learning at the Botanical Gardens.",
            "lat": -17.7980,
            "lon": 31.0513,
            "address": "Harare Botanical Gardens"
        },
    ]

    import pandas as pd
    from datetime import date

    # --- Sidebar filter ---
    st.sidebar.header("Eco Places & Events Filter")
    show_places = st.sidebar.checkbox("Show Green Places", value=True, key="places_filter")
    show_events = st.sidebar.checkbox("Show Events", value=True, key="events_filter")
    event_date = st.sidebar.date_input("Show events from date", date.today(), key="events_date")

    # --- Prepare DataFrames for mapping ---
    places_df = pd.DataFrame(PLACES)
    events_upcoming = [e for e in EVENTS if e["date"] >= str(event_date)]
    events_df = pd.DataFrame(events_upcoming)

    # --- Map Plot ---
    st.subheader("Map View")
    map_data = pd.DataFrame()
    if show_places and not places_df.empty:
        map_data = pd.concat([map_data, places_df[["lat","lon"]]])
    if show_events and not events_df.empty:
        map_data = pd.concat([map_data, events_df[["lat","lon"]]])
    if not map_data.empty:
        st.map(map_data)
    else:
        st.info("No places or events to map for your filter.")

    # --- Places List ---
    if show_places:
        st.subheader("🌿 Eco-Friendly Places")
        for p in PLACES:
            st.markdown(f"**{p['name']}** ({p['type']})")
            st.caption(p["address"])
            st.write(p["desc"])
            if p["website"]:
                st.write(f"[Website]({p['website']})")

    # --- Events List ---
    if show_events:
        st.subheader("📅 Upcoming Environmental Events")
        for e in events_upcoming:
            st.markdown(f"**{e['title']}** - {e['date']} {e['time']}")
            st.caption(e["address"])
            st.write(e["desc"])

    # (Optional) Submission form for suggestions
    st.sidebar.header("Suggest a Place or Event")
    with st.sidebar.form("submit"):
        sub_type = st.selectbox("Type", ["Place", "Event"])
        sub_name = st.text_input("Name or Title")
        sub_desc = st.text_area("Description")
        sub_addr = st.text_input("Address/Location")
        sub_date = st.date_input("Event Date", date.today())
        sub_time = st.text_input("Event Time (hh:mm)", "")
        submitted = st.form_submit_button("Submit")
        if submitted:
            st.sidebar.success("Thank you for your suggestion!")
# --- Kids Animated Theme (bottom, all pages) ---
if theme_key == "kids":
    st.markdown(
        """
    <style>
    body, .stApp { background: #21202e !important; position: relative; overflow-x: hidden;}
    .eco-emoji-bg {
        position: fixed; z-index: 0; inset: 0; pointer-events: none;
    }
    .eco-emoji-bg span {
        position: absolute; opacity: 0.07; font-size: 5em; user-select: none;
        animation: eco-emoji-float 18s linear infinite;
    }
    @keyframes eco-emoji-float {
        0% { transform: translateY(40vh) scale(1);}
        100% { transform: translateY(-60vh) scale(1.15);}
    }
    .floating-emoji {
        position:fixed; font-size:2.5em; z-index:9999; pointer-events:none;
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
    floating_emojis = ["♻️", "🌱", "🦸‍♂️", "✨", "😊", "🦸‍♀️", "🏆", "🌏"]
    for _ in range(6):
        left = random.randint(5, 90)
        top = random.randint(70, 90)
        emoji = random.choice(floating_emojis)
        st.markdown(
            f"<div class='floating-emoji' style='left:{left}vw; top:{top}vh;'>{emoji}</div>",
            unsafe_allow_html=True
        )
    messages = [
        "Wow! Every bottle you recycle helps save the Earth! 🎉",
        "You’re an Eco Superhero! 🦸‍♂️ Keep it up!",
        "Recycling is awesome—and so are you! 😎♻️",
        "High five for helping the planet! ✋🌍",
        "Eco Hero Status: Unlocked! 🌱🏆"
    ]
    st.success(random.choice(messages))