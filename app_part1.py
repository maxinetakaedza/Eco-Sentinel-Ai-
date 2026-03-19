import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import streamlit as st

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