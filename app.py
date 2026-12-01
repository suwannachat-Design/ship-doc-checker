import base64
import hashlib
import html
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher

import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps
from streamlit_cropper import st_cropper
from streamlit_paste_button import paste_image_button

st.set_page_config(page_title="ตรวจสอบเอกสารส่งออกทางเรือ", page_icon="🚢", layout="wide")

LIGHT_LABEL, DARK_LABEL = "☀️ Light", "🌙 Dark"

THEMES = {
    "light": """
    --bg:#F4F7FB; --surface:#FFFFFF; --surface2:#F8FAFC; --border:#E2E8F0; --shadow:rgba(15,23,42,.06);
    --text:#1E293B; --muted:#64748B; --navy:#1E3A8A; --accent:#F97316; --accent-ink:#C2410C; --focus:rgba(37,99,235,.25);
    --input-bg:#FFFFFF; --sidebar-bg:#FFFFFF; --code-bg:#F8FAFC; --dz-bg:#F8FAFC;
    --hero-bg:#1E3A8A; --btn-bg:#EA580C; --btn-hover:#C2410C;
    --ok-bg:#D1FAE5; --ok-fg:#047857; --ok-bd:#A7F3D0;
    --warn-bg:#FEF3C7; --warn-fg:#92400E; --warn-bd:#FDE68A;
    --bad-bg:#FEE2E2; --bad-fg:#B91C1C; --bad-bd:#FECACA;
    --miss-bg:#DBEAFE; --miss-fg:#1D4ED8; --miss-bd:#BFDBFE;
    """,
    "dark": """
    --bg:#0F172A; --surface:#1E293B; --surface2:#162033; --border:#334155; --shadow:rgba(0,0,0,.35);
    --text:#E2E8F0; --muted:#94A3B8; --navy:#BFDBFE; --accent:#FB923C; --accent-ink:#FDBA74; --focus:rgba(96,165,250,.35);
    --input-bg:#162033; --sidebar-bg:#1E293B; --code-bg:#162033; --dz-bg:#162033;
    --hero-bg:#1E3A8A; --btn-bg:#EA580C; --btn-hover:#F97316;
    --ok-bg:rgba(52,211,153,.15); --ok-fg:#6EE7B7; --ok-bd:rgba(52,211,153,.4);
    --warn-bg:rgba(251,191,36,.15); --warn-fg:#FCD34D; --warn-bd:rgba(251,191,36,.4);
    --bad-bg:rgba(248,113,113,.15); --bad-fg:#FCA5A5; --bad-bd:rgba(248,113,113,.4);
    --miss-bg:rgba(96,165,250,.15); --miss-fg:#93C5FD; --miss-bd:rgba(96,165,250,.4);
    """,
}

APP_CSS = """

:root { --card-shadow: 0 1px 2px var(--shadow), 0 4px 14px var(--shadow); }

/* ---------- ฟอนต์ไทยแบบไม่มีหัว (loopless) ใช้ทั้งแอป ---------- */
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp select,
.stApp td, .stApp th, .stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stWidgetLabel"],
.stApp [data-baseweb] input, .stApp [data-baseweb] textarea {
    font-family: 'Noto Sans Thai', 'Prompt', sans-serif !important;
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
    font-family: 'Prompt', 'Noto Sans Thai', sans-serif !important;
}
/* ช่องที่ใช้ฟอนต์ monospace ให้ตัวไทยตกมาใช้ฟอนต์ไม่มีหัวด้วย */
.stApp .diffbox, .stApp .rtable td.rt-val, .stApp [data-testid="stCode"] pre, .stApp [data-testid="stCode"] code {
    font-family: 'Source Code Pro', Consolas, 'Noto Sans Thai', monospace !important;
}
html { font-size: 17px; }

/* ---------- พื้นหลัง / ตัวหนังสือ ---------- */
.stApp {
    font-family: 'Noto Sans Thai', 'Leelawadee UI', 'Segoe UI', Tahoma, sans-serif;
    color: var(--text); line-height: 1.65; background: var(--bg) !important;
}
[data-testid="stAppViewContainer"], [data-testid="stMain"], .main { background: transparent !important; }
header[data-testid="stHeader"] { background: transparent !important; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.5rem; max-width: 1100px; }

.stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] p,
[data-testid="stCheckbox"] p, [data-testid="stRadio"] p { color: var(--text); }
[data-testid="stWidgetLabel"] p, [data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p { font-weight: 500; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted) !important; }
.stApp h1, .stApp h2, .stApp h3 { font-family: 'Prompt', 'Noto Sans Thai', sans-serif; color: var(--navy); }
hr { border-color: var(--border) !important; }

/* ---------- ส่วนหัว (แถบสีกรมท่า ตัวอักษรกลาง) ---------- */
.hero {
    text-align: center; padding: 26px 24px 22px; margin-bottom: 22px; border-radius: 20px;
    background: var(--hero-bg); box-shadow: var(--card-shadow);
}
.hero, .hero div { color: #fff !important; }
.hero-icon { font-size: 1.9rem; line-height: 1; margin-bottom: 6px; }
.hero-title { font-family: 'Prompt', 'Noto Sans Thai', sans-serif; font-size: 1.75rem; font-weight: 700; line-height: 1.3; }
.hero-title span { color: #FDBA74 !important; }
.hero-sub { color: #DBEAFE !important; font-size: .95rem; margin-top: 4px; }
.hero-credit { margin-top: 14px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.logo-chip { background: #fff; border-radius: 12px; padding: 5px 12px; display: inline-flex; }
.logo-chip img { height: 42px; width: auto; display: block; }
.credit-text { font-size: .8rem; line-height: 1.5; }
.hero .credit-text { color: #BFDBFE !important; }
.credit-text .nw { white-space: nowrap; }

/* ---------- แถบด้านซ้าย ---------- */
[data-testid="stSidebar"], [data-testid="stSidebar"] div[data-testid="stSidebarContent"] { background: var(--sidebar-bg) !important; }
[data-testid="stSidebar"] { border-right: 1px solid var(--border); }

/* ---------- การ์ด ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--surface) !important; border: 1px solid var(--border) !important; border-radius: 18px;
    box-shadow: var(--card-shadow); padding: 10px 12px;
}
.doc-head {
    display: block; margin-bottom: 8px; font-weight: 700; font-size: .95rem; letter-spacing: .01em;
    color: var(--accent-ink);
}
.sec-title {
    font-family: 'Prompt', 'Noto Sans Thai', sans-serif; font-size: 1.25rem; font-weight: 700;
    color: var(--navy); margin: 28px 0 12px; display: flex; align-items: center; gap: 10px;
}
.sec-title::before { content: ""; width: 5px; height: 1.2em; border-radius: 3px; background: var(--accent); }

/* ---------- ช่องกรอก ---------- */
div[data-baseweb="input"], div[data-baseweb="textarea"], div[data-baseweb="base-input"], div[data-baseweb="select"] > div {
    background: var(--input-bg) !important; border: 1px solid var(--border) !important; border-radius: 12px !important; box-shadow: none;
}
div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within {
    border-color: #2563EB !important; box-shadow: 0 0 0 3px var(--focus) !important;
}
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea, div[data-baseweb="base-input"] input {
    color: var(--text) !important; -webkit-text-fill-color: var(--text) !important; background: transparent !important; font-size: 1rem;
}
div[data-baseweb="input"] button { background: transparent !important; color: var(--muted) !important; }

/* ---------- อัปโหลดไฟล์ ---------- */
[data-testid="stFileUploaderDropzone"] {
    border: 2px dashed var(--border) !important; background: var(--dz-bg) !important; border-radius: 14px;
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--accent) !important; }
[data-testid="stFileUploaderDropzone"] small, [data-testid="stFileUploaderDropzone"] span,
[data-testid="stFileUploaderDropzone"] div { color: var(--muted) !important; }
[data-testid="stFileUploaderDropzone"] button {
    background: var(--surface) !important; color: var(--text) !important; border: 1px solid var(--border) !important; border-radius: 999px;
}

/* ---------- กล่องข้อความ / โค้ด ---------- */
[data-testid="stAlert"] {
    background: var(--surface2) !important; border: 1px solid var(--border) !important;
    border-left: 4px solid var(--accent) !important; border-radius: 14px; box-shadow: none;
}
[data-testid="stAlert"], [data-testid="stAlert"] p, [data-testid="stAlert"] div { color: var(--text) !important; }
[data-testid="stAlert"] div { background: transparent !important; }
[data-testid="stCode"] pre { background: var(--code-bg) !important; border: 1px solid var(--border); border-radius: 12px; }
[data-testid="stCode"] pre, [data-testid="stCode"] pre code, [data-testid="stCode"] pre span { color: var(--text) !important; }

/* ---------- ปุ่มวางภาพ (ส่วนเสริมภายนอก) ---------- */
.stElementContainer:has(> iframe[height="0"]), .element-container:has(> iframe[height="0"]) { position: absolute; width: 0; height: 0; overflow: hidden; margin: 0; }
iframe[title*="paste"] { width: 210px !important; max-width: 100%; border-radius: 12px; background: transparent !important; color-scheme: light !important; }

/* ---------- ปุ่ม ---------- */
button[kind="primary"] {
    background: var(--btn-bg) !important; color: #fff !important; border: none !important;
    border-radius: 14px; font-weight: 600; font-size: 1.05rem; padding: .75rem 1rem;
    box-shadow: 0 2px 8px rgba(234,88,12,.25); transition: background .12s ease, transform .12s ease;
}
button[kind="primary"] p, button[kind="primary"] span, button[kind="primary"] div { color: #fff !important; -webkit-text-fill-color: #fff !important; }
button[kind="primary"]:hover { background: var(--btn-hover) !important; transform: translateY(-1px); }
button[kind="primary"]:active { transform: translateY(1px); }
button[kind="secondary"], .stDownloadButton button {
    background: var(--surface) !important; color: var(--text) !important; border: 1px solid var(--border) !important;
    border-radius: 999px; font-weight: 600; box-shadow: none; transition: border-color .12s ease, color .12s ease;
}
button[kind="secondary"]:hover, .stDownloadButton button:hover { color: var(--accent-ink) !important; border-color: var(--accent) !important; }

/* ---------- ผลการตรวจ ---------- */
.banner {
    display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
    padding: 14px 20px; border-radius: 16px; font-weight: 600; font-size: 1.05rem; margin-bottom: 16px;
}
.banner-time { font-weight: 400; font-size: .85rem; opacity: .85; }
.banner.ok   { background: var(--ok-bg);   color: var(--ok-fg);   border: 1px solid var(--ok-bd); }
.banner.warn { background: var(--warn-bg); color: var(--warn-fg); border: 1px solid var(--warn-bd); }
.banner.bad  { background: var(--bad-bg);  color: var(--bad-fg);  border: 1px solid var(--bad-bd); }
.stat {
    text-align: center; padding: 14px 8px; border-radius: 16px; background: var(--surface);
    border: 1px solid var(--border); border-top: 4px solid var(--border); box-shadow: var(--card-shadow);
}
.stat-n { font-family: 'Prompt', 'Noto Sans Thai', sans-serif; font-size: 2rem; font-weight: 700; line-height: 1.1; color: var(--navy); }
.stat-l { font-size: .9rem; color: var(--muted); margin-top: 2px; }
.stat.ok { border-top-color: #10B981; } .stat.near { border-top-color: #F59E0B; }
.stat.bad { border-top-color: #EF4444; } .stat.miss { border-top-color: #3B82F6; }
.item-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; gap: 8px; }
.item-title { font-family: 'Prompt', 'Noto Sans Thai', sans-serif; font-weight: 600; font-size: 1.1rem; color: var(--navy); }
.pill { padding: 3px 12px; border-radius: 999px; font-size: .85rem; font-weight: 600; white-space: nowrap; }
.pill.ok   { background: var(--ok-bg);   color: var(--ok-fg); }
.pill.near { background: var(--warn-bg); color: var(--warn-fg); }
.pill.bad  { background: var(--bad-bg);  color: var(--bad-fg); }
.pill.miss { background: var(--miss-bg); color: var(--miss-fg); }
.callout { padding: 10px 14px; border-radius: 12px; font-weight: 600; font-size: .95rem; margin: 4px 0 10px; }
.callout.bad  { background: var(--bad-bg);  color: var(--bad-fg);  border: 1px solid var(--bad-bd); }
.callout.warn { background: var(--warn-bg); color: var(--warn-fg); border: 1px solid var(--warn-bd); }
.diffbox {
    font-family: 'Source Code Pro', Consolas, 'Noto Sans Thai', monospace; font-size: .92rem; line-height: 1.7;
    white-space: pre-wrap; word-break: break-word; padding: 1rem; border-radius: 12px;
    background: var(--code-bg); border: 1px solid var(--border); color: var(--text);
}
.diffbox mark { padding: 1px 5px; border-radius: 5px; font-weight: 700; }
.diffbox mark.bad  { background: var(--bad-bg);  color: var(--bad-fg);  border: 1px solid var(--bad-bd); }
.diffbox mark.warn { background: var(--warn-bg); color: var(--warn-fg); border: 1px solid var(--warn-bd); }
.rt-wrap { overflow-x: auto; margin-bottom: 12px; }
.rtable {
    width: 100%; border-collapse: separate; border-spacing: 0; font-size: .95rem;
    border-radius: 16px; overflow: hidden; background: var(--surface); border: 1px solid var(--border); box-shadow: var(--card-shadow);
}
.rtable th { text-align: left; padding: 11px 16px; font-size: .82rem; font-weight: 600; color: var(--muted); background: var(--surface2); border-bottom: 1px solid var(--border); }
.rtable td { padding: 10px 16px; border-bottom: 1px solid var(--border); color: var(--text); vertical-align: middle; }
.rtable tr:last-child td { border-bottom: none; }
.rtable td.rt-label { font-weight: 600; white-space: nowrap; color: var(--navy); }
.rtable td.rt-val { font-family: 'Source Code Pro', Consolas, 'Noto Sans Thai', monospace; font-size: .88rem; word-break: break-word; }
.rtable td.rt-st { text-align: right; white-space: nowrap; }
.rtable tr.rt-bad td  { background: var(--bad-bg); }
.rtable tr.rt-near td { background: var(--warn-bg); }
.rtable tr.rt-miss td { background: var(--miss-bg); }
.rt-more { color: var(--muted); font-size: .78rem; }
.rt-empty { color: var(--muted); }
"""


if "theme_mode" not in st.session_state:
    _qp = st.query_params.get("theme")
    _start_dark = (_qp == "dark") or (_qp is None and st.get_option("theme.base") == "dark")
    st.session_state["theme_mode"] = DARK_LABEL if _start_dark else LIGHT_LABEL


def _save_theme():
    """จำธีมไว้ใน URL (?theme=dark) รีเฟรชหน้าแล้วธีมไม่หาย"""
    st.query_params["theme"] = "dark" if st.session_state.get("theme_mode") == DARK_LABEL else "light"


_theme = "dark" if st.session_state.get("theme_mode") == DARK_LABEL else "light"
# @import ต้องอยู่หน้าสุดของ <style> ไม่งั้นเบราว์เซอร์จะข้าม (ฟอนต์ไม่มีหัวเลยไม่โหลด)
FONT_IMPORT = "@import url('https://fonts.googleapis.com/css2?family=Prompt:wght@500;600;700&family=Noto+Sans+Thai:wght@400;500;600;700&display=swap');"
st.markdown("<style>" + FONT_IMPORT + ":root{" + THEMES[_theme] + "}" + APP_CSS + "</style>", unsafe_allow_html=True)

# ปุ่มวางภาพเป็นส่วนเสริมที่วาดพื้นหลังเองตามธีม config (ดำเมื่อเปิดจาก start_dark) CSS ภายนอกแตะไม่ถึง
# จึงใช้สคริปต์เล็กๆ ทำให้พื้นหลังข้างในโปร่งใส (iframe เป็น origin เดียวกับแอป เข้าถึงได้)
components.html(
    """<script>
    (function () {
      function fix() {
        try {
          window.parent.document.querySelectorAll('iframe[title*="paste"]').forEach(function (f) {
            f.style.setProperty('color-scheme', 'light', 'important');
            f.style.setProperty('background', 'transparent', 'important');
            var d = f.contentDocument;
            if (!d || !d.body) return;
            var els = [d.documentElement, d.body].concat(Array.from(d.body.querySelectorAll('#root, div')));
            els.forEach(function (e) { e.style.setProperty('background', 'transparent', 'important'); });
          });
        } catch (e) {}
      }
      fix(); setInterval(fix, 300);
    })();
    </script>""",
    height=0,
)

OK, NEAR, BAD, MISS = "✅ ตรงกัน", "🟡 ใกล้เคียง", "❌ ไม่ตรง", "⚠️ ขาดข้อมูล"

DEMO_MODE = "โหมดทดลอง (พิมพ์/แก้ข้อความเอง)"
AI_MODE = "ใช้ AI อ่านภาพเอกสาร"

SINGLE_VIEW = "ตรวจทีละชุด"
BATCH_VIEW = "ตรวจหลายชุด (Batch)"
MAX_BATCH = 20  # จำนวนชุดสูงสุดต่อรอบ (กันโควตา API ฟรีเต็ม)
ERR = "⛔ อ่านไม่สำเร็จ"
STATUS_CLS = {OK: "ok", NEAR: "near", BAD: "bad", MISS: "miss", ERR: "miss"}
SET_LABEL = {OK: "✅ ตรงทุกรายการ", NEAR: "🟡 ควรตรวจซ้ำ", BAD: "❌ มีจุดไม่ตรง", ERR: ERR}
ROW_CLS = {OK: "", NEAR: "rt-near", BAD: "rt-bad", MISS: "rt-miss"}

IMG_TYPES = ["png", "jpg", "jpeg", "webp"]
LEFT_TITLES = {"SI": "Shipping Instruction (SI)", "MB/L": "Master Bill of Lading (MB/L)"}
LEFT_TYPES = {"SI": "Shipping Instruction", "MB/L": "Master Bill of Lading"}
CREDIT_TEXT = (
    "จัดทำเพื่อการศึกษาเท่านั้น<br>"
    "<span class='nw'>โดยนักศึกษามหาวิทยาลัยศรีปทุม</span><br>"
    "<span class='nw'>วิทยาลัยโลจิสติกส์การบิน และสมาร์ทโมบิลิตี้</span>"
)
LOGO_B64 = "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"
MAX_SIDE = 1600  # ด้านยาวสุดของภาพที่ส่งให้ AI (อย่าลดต่ำกว่า 1200 ตัวเลขจะอ่านยาก)

DEMO_SI = {
    "shipping_marks": "ABC TRADING\nPO NO. 45-2210\nLOS ANGELES\nC/NO. 1-1200\nMADE IN THAILAND",
    "description": "FROZEN SHRIMP (PENAEUS VANNAMEI)\nHS CODE 0306.17\n1200 CARTONS\nNET WEIGHT 14,400.00 KGS",
}
DEMO_BL = {
    "shipping_marks": "ABC TRADING\nPO NO. 45-2201\nLOS ANGELES\nC/NO.1-1200\nMADE IN THAILAND",
    "description": "FROZEN SHRIMPS (PENAEUS VANNAMEI)\nHS CODE 0306.17\n1,200 CARTONS\nNET WEIGHT 14,400.00 KGS",
}

PROMPT = (
    "This is a cropped image from a shipping document ({doc_type}). "
    "Extract ONLY these fields:\n"
    "shipping_marks = full text under 'Marks and Numbers' / 'Shipping Marks'.\n"
    "description = full text of 'Description of Goods' (every line, NOT the marks).\n"
    "{extra}"
    "Copy EXACTLY as written, including typos. Keep line breaks. "
    "Use an empty string if not found. "
    "Never output names, addresses, phone numbers of shipper, consignee or notify party. "
    "Return ONLY valid JSON with keys: {keys}."
)

EXTRA_PROMPT = {
    "pkgs": (
        "package_count = the TOTAL number of packages with its unit exactly as written "
        "(e.g. '20 BOXES', '1,200 CARTONS', '6 PACKAGES'). Look in the 'No. of packages' / 'NO.OF PKGS.' column first, "
        "otherwise in a line such as '(TOTAL : SIX PACKAGES ONLY)'. "
        "If the image has no column header, a standalone count line printed on its own "
        "(e.g. '1 PALLET' placed above/beside the marks) takes priority over the '(TOTAL : ... ONLY)' line. "
        "Always write the number in digits (e.g. write '1 PALLET', not 'ONE PALLET'). "
        "Still copy EVERY line of the description into description, including any package line "
        "(e.g. '( 1 PALLET, 5 BOXES)'); do NOT remove anything from description. "
        "Use an empty string if the document does not state a package total.\n"
    ),
    "weights": (
        "gross_weight = the TOTAL gross weight with its unit exactly as written "
        "(e.g. '893.580 KGS'), not per-item weights.\n"
        "measurement = the TOTAL measurement/volume with its unit exactly as written "
        "(e.g. '4.586 CBM' or '4.586 M3').\n"
        "Use an empty string for these two if not found.\n"
    ),
    "vessel": (
        "vessel_name = the vessel (ship) name only, without 'V.', 'VOY' or the voyage number.\n"
        "voyage_no = the voyage number only (e.g. '2623N').\n"
        "on_board_date = the 'shipped on board' date exactly as written (e.g. '20/11/2026').\n"
        "Use an empty string for these three if not found.\n"
    ),
    "ids": (
        "container_numbers = JSON array of every container number (4 letters + 7 digits).\n"
        "seal_numbers = JSON array of every seal number. Seal number ONLY: leave out a container size written "
        "after it (e.g. for 'ABC12345/40'HC' return 'ABC12345').\n"
        "Use an empty array [] for these two if none are found.\n"
    ),
}
EXTRA_KEYS = {
    "pkgs": ["package_count"],
    "weights": ["gross_weight", "measurement"],
    "vessel": ["vessel_name", "voyage_no", "on_board_date"],
    "ids": ["container_numbers", "seal_numbers"],
}


# ---------------------------------------------------------------- รูปภาพ
def to_jpeg(img):
    """ย่อภาพ (ถ้าใหญ่เกิน) แล้วแปลงเป็น JPEG เก็บสี RGB ไว้ให้อ่านชัด"""
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, optimize=True)
    return buf.getvalue(), "image/jpeg"


def image_input(label, key, use_crop):
    """รับภาพจากคลิปบอร์ด (วางได้เลย) หรืออัปโหลดไฟล์ คืนค่า list ของ (bytes, mime)"""
    ss = st.session_state
    pasted = ss.setdefault(f"{key}_pasted", [])  # ภาพที่วางไว้ (bytes)
    seen = ss.setdefault(f"{key}_seen", set())   # กันวางภาพเดิมซ้ำตอนหน้ารีเฟรช

    paste = paste_image_button(
        "📋 วางภาพจากคลิปบอร์ด",
        key=f"{key}_paste",
        background_color="#2563eb",
        hover_background_color="#1d4ed8",
    )
    if paste.image_data is not None:
        buf = io.BytesIO()
        paste.image_data.save(buf, format="PNG")
        data = buf.getvalue()
        h = hashlib.md5(data).hexdigest()
        if h not in seen:
            seen.add(h)
            pasted.append(data)

    files = st.file_uploader("หรืออัปโหลดไฟล์ภาพ", type=IMG_TYPES,
                             accept_multiple_files=True, key=f"{key}_up")

    sources = list(pasted) + [f.getvalue() for f in (files or [])]
    if pasted and st.button("🗑️ ล้างภาพที่วางไว้", key=f"{key}_clear"):
        pasted.clear()
        st.rerun()

    out = []
    for idx, data in enumerate(sources):
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
        if use_crop:
            img.thumbnail((1800, 1800))  # ให้หน้าจอครอปไม่หนัก
            st.caption(f"{label} - ภาพที่ {idx + 1}: ลากกรอบให้ครอบเฉพาะ Marks และ Description")
            hid = hashlib.md5(data).hexdigest()[:8]
            img = st_cropper(img, realtime_update=True, box_color="#00AA00",
                             aspect_ratio=None, key=f"{key}_crop_{idx}_{hid}")
        else:
            st.caption(f"{label} - ภาพที่ {idx + 1}")
            st.image(img, width=420)
        out.append(to_jpeg(img))
    return out


# ---------------------------------------------------------------- เรียก Gemini
def call_gemini(api_key, model, images, doc_type, opts=(), retries=3):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": api_key}  # ส่ง key ทาง header ไม่ให้หลุดใน URL

    prompt = PROMPT.format(
        doc_type=doc_type,
        extra="".join(EXTRA_PROMPT[o] for o in opts),
        keys=", ".join(["shipping_marks", "description"] + [k for o in opts for k in EXTRA_KEYS[o]]),
    )
    parts = [{"text": prompt}]
    for data, mime in images:
        parts.append({
            "inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode("utf-8")}
        })

    gen_cfg = {
        "temperature": 0,
        "responseMimeType": "application/json",
    }
    if "2.5" in model:
        # ปิดการคิด = เร็วขึ้นมาก (ใช้ได้เฉพาะรุ่น 2.5 รุ่น 3.x ใช้วิธีอื่น จึงไม่ส่ง)
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}

    res = None
    for attempt in range(retries + 2):
        payload = {"contents": [{"parts": parts}], "generationConfig": gen_cfg}
        res = requests.post(url, json=payload, headers=headers, timeout=90)
        if res.status_code == 400:
            # ถ้าโมเดลไม่รับค่าเสริมตัวใดตัวหนึ่ง ถอดออกทีละตัวแล้วลองใหม่
            if "thinkingConfig" in gen_cfg:
                gen_cfg.pop("thinkingConfig")
                continue
            if "responseMimeType" in gen_cfg:
                gen_cfg.pop("responseMimeType")
                continue
        if res.status_code in (429, 500, 503):
            time.sleep(2 ** attempt * 2)  # โควตาฟรีเต็ม รอแล้วลองใหม่
            continue
        break

    if res.status_code == 429:
        raise Exception("โควตา API ฟรีเต็มชั่วคราว (429) กรุณารอ 1 นาทีแล้วกดตรวจใหม่")
    if res.status_code != 200:
        raise Exception(f"Gemini API Error ({res.status_code}): {res.text[:300]}")

    try:
        raw = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
        data = json.loads(raw)
        if isinstance(data, list) and data:
            data = data[0]
        out = {
            "shipping_marks": str(data.get("shipping_marks", "") or ""),
            "description": str(data.get("description", "") or ""),
        }
        if "pkgs" in opts:
            out["package_count"] = str(data.get("package_count", "") or "")
        if "weights" in opts:
            for k in ("gross_weight", "measurement"):
                out[k] = str(data.get(k, "") or "")
        if "vessel" in opts:
            for k in ("vessel_name", "voyage_no", "on_board_date"):
                out[k] = str(data.get(k, "") or "")
        if "ids" in opts:
            for k in ("container_numbers", "seal_numbers"):
                v = data.get(k, []) or []
                if isinstance(v, str):
                    v = re.split(r"[,;/\s]+", v)
                out[k] = [str(x).strip() for x in v if str(x).strip()]
        return out
    except Exception:
        raise Exception("อ่านคำตอบจาก AI ไม่สำเร็จ ลองครอปภาพให้ชัดขึ้นแล้วตรวจใหม่")


def cache_key(images, model, doc_type, opts=()):
    h = hashlib.md5()
    h.update(f"{model}|{doc_type}|{','.join(opts)}".encode("utf-8"))
    for data, _ in images:
        h.update(data)
    return h.hexdigest()


def extract_both(si_imgs, bl_imgs, api_key, model, opts=(), left_type="Shipping Instruction"):
    ss = st.session_state
    ss.setdefault("ai_cache", {})

    jobs = {
        "si": (si_imgs, left_type),
        "bl": (bl_imgs, "Bill of Lading"),
    }
    keys = {k: cache_key(i, model, d, opts) for k, (i, d) in jobs.items()}
    results, todo = {}, {}
    for k, key in keys.items():
        if key in ss["ai_cache"]:
            results[k] = ss["ai_cache"][key]
        else:
            todo[k] = jobs[k]

    if todo:
        with ThreadPoolExecutor(max_workers=2) as ex:
            futs = {k: ex.submit(call_gemini, api_key, model, i, d, opts) for k, (i, d) in todo.items()}
            for k, f in futs.items():
                results[k] = f.result()
                ss["ai_cache"][keys[k]] = results[k]

    return results["si"], results["bl"], len(todo) == 0


# ---------------------------------------------------------------- เปรียบเทียบ
def tokens(s):
    s = re.sub(r"(?<=\d),(?=\d{3})", "", str(s).upper())
    return re.findall(r"\d+\.\d+|\d+|[A-Z]+", s)


def diff_notes(ta, tb, left="SI"):
    sm = SequenceMatcher(None, ta, tb, autojunk=False)
    notes, critical, k = [], False, 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        k += 1
        a, b = " ".join(ta[i1:i2]), " ".join(tb[j1:j2])
        if any(ch.isdigit() for ch in a + b):
            critical = True
        ctx = " ".join(ta[max(0, i1 - 3):i1])
        near = f" (ถัดจาก '{ctx}')" if ctx else ""
        if op == "replace" and (i2 - i1 >= 3 or j2 - j1 >= 3):
            # ข้อความยาวคนละเรื่องกัน แยกบอกทีละฝั่งจะอ่านง่ายกว่า
            notes.append(f"จุดที่ {k} — มีเฉพาะใน {left}: **{a}**{near}")
            notes.append(f"จุดที่ {k} — มีเฉพาะใน B/L: **{b}**{near}")
        elif op == "replace":
            notes.append(f"จุดที่ {k} — เขียนไม่ตรงกัน: {left} **{a}** ↔ B/L **{b}**{near}")
        elif op == "delete":
            notes.append(f"จุดที่ {k} — มีเฉพาะใน {left} (B/L ไม่มี): **{a}**{near}")
        else:
            notes.append(f"จุดที่ {k} — มีเฉพาะใน B/L ({left} ไม่มี): **{b}**{near}")
    return notes, critical


def compare_field(a, b, strict, left="SI"):
    a, b = str(a or "").strip(), str(b or "").strip()
    if not a or not b:
        return MISS, ["ไม่มีข้อมูลในเอกสารฝั่งใดฝั่งหนึ่งหรือทั้งสองฝั่ง"]
    if " ".join(a.upper().split()) == " ".join(b.upper().split()):
        return OK, []
    ta, tb = tokens(a), tokens(b)
    if ta == tb:
        return NEAR, ["ต่างกันแค่เครื่องหมาย ช่องว่าง หรือการขึ้นบรรทัดใหม่"]
    notes, critical = diff_notes(ta, tb, left)
    if strict or critical:
        return BAD, notes
    ratio = SequenceMatcher(None, ta, tb, autojunk=False).ratio()
    return (NEAR if ratio >= 0.9 else BAD), notes


def norm_id(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper())


def _iso_values():
    vals, v = {}, 10
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        if v % 11 == 0:  # ISO 6346 ข้ามค่าที่หาร 11 ลงตัว
            v += 1
        vals[c] = v
        v += 1
    return vals


ISO_VALS = _iso_values()


def iso6346_ok(num):
    """เช็กรูปแบบเลขตู้ (4 ตัวอักษร + 7 ตัวเลข) และ check digit ตัวสุดท้าย"""
    if not re.fullmatch(r"[A-Z]{4}\d{7}", num):
        return False
    total = sum((ISO_VALS[c] if c.isalpha() else int(c)) * (2 ** i) for i, c in enumerate(num[:10]))
    return total % 11 % 10 == int(num[10])


# ขนาดตู้ที่มักพ่วงท้ายเลข Seal เช่น "THBR64626/40'HC", "ABC123 40HQ", "XYZ99 20GP"
CNTR_SIZE_TAIL = re.compile(
    r"(?:[\s/,\-]+|^)(?:20|40|45)\s*(?:['\u2019`\u00b4\"]\s*(?:HC|HQ|GP|DC|RF|RH|OT|FR|TK|STD)?|(?:HC|HQ|GP|DC|RF|RH|OT|FR|TK|STD|FT))\s*$",
    re.I,
)


def strip_cntr_size(s):
    return CNTR_SIZE_TAIL.sub("", str(s or "").strip())


def compare_ids(a_list, b_list, is_container, left="SI"):
    size_cut = False
    if not is_container:  # Seal: ตัดขนาดตู้ (เช่น /40'HC) ออกก่อนเทียบ ไม่ใช่ส่วนหนึ่งของเลข Seal
        cut_a = [strip_cntr_size(x) for x in a_list]
        cut_b = [strip_cntr_size(x) for x in b_list]
        size_cut = cut_a != [str(x).strip() for x in a_list] or cut_b != [str(x).strip() for x in b_list]
        a_list, b_list = cut_a, cut_b
    a = sorted({norm_id(x) for x in a_list if norm_id(x)})
    b = sorted({norm_id(x) for x in b_list if norm_id(x)})
    if not a or not b:
        return MISS, ["ไม่พบเบอร์ในเอกสารฝั่งใดฝั่งหนึ่งหรือทั้งสองฝั่ง (เช็กว่าแคปช่องนี้มาด้วยหรือยัง)"]
    notes = []
    only_a = [x for x in a if x not in b]
    only_b = [x for x in b if x not in a]
    if only_a:
        notes.append(f"มีใน {left} แต่ไม่มีใน B/L: **{', '.join(only_a)}**")
    if only_b:
        notes.append(f"มีใน B/L แต่ไม่มีใน {left}: **{', '.join(only_b)}**")
    status = BAD if notes else OK
    if is_container:
        bad = sorted({x for x in a + b if not iso6346_ok(x)})
        if bad:
            notes.append(
                f"เลขตู้ไม่ผ่านการตรวจ check digit: **{', '.join(bad)}** "
                "(อาจอ่านผิดหรือพิมพ์ผิด ตรวจกับเอกสารจริง)"
            )
            if status == OK:
                status = NEAR
    if size_cut:
        notes.append("ℹ️ ตัดขนาดตู้ที่ต่อท้ายเลข Seal (เช่น /40'HC) ออกก่อนเทียบ เพราะไม่ใช่เลข Seal")
    return status, notes


BOILERPLATE = [
    re.compile(r"CFS\s*/\s*CFS", re.I),
    re.compile(r"SAID\s+TO\s+(?:CONTAIN|BE)\s*:?\s*-?", re.I),
    re.compile(r"\"?\s*FREIGHT\s+PRE-?PAID\s*\"?", re.I),  # ข้ามเงียบๆ ไม่แสดงโน้ต
    re.compile(r"SHIPPER'?S?\s+LOAD\s*,?\s*(?:STOW(?:AGE)?\s*,?\s*)?(?:AND|&)\s+COUNT", re.I),
]


# ข้อความที่ตั้งใจข้ามการตรวจ: (ชื่อที่แสดงในโน้ต, รูปแบบ regex)
FREIGHT_COLLECT_RULE = (
    "FREIGHT COLLECT (เป็นเงื่อนไขการชำระค่าระวาง Term of payment ไม่เกี่ยวกับข้อมูลสินค้า/Marks)",
    [re.compile(r"\"?\s*FREIGHT\s+COLLECT\s*\"?", re.I)],
)
CONTAINER_LINE_RULE = (
    "CONTAINER NO. (เป็นเลขตู้ ไม่เกี่ยวกับข้อมูลในช่อง Shipping Marks และ Description)",
    [re.compile(
        r"CONTAINER\s*(?:NOS?\.?|NUMBERS?)\s*[:.\-]?"  # ป้ายชื่อ "CONTAINER NO.:" เฉยๆ ก็ข้าม
        r"(?:\s*[A-Z]{4}\s?\d{6,7}"                       # ถ้ามีเลขตู้ตามมาก็ข้ามด้วย
        r"(?:\s*[/,&]\s*[A-Z]{0,4}\s?\d{4,7}[A-Z0-9]*)*)?", re.I)],
)

IGNORE_RULES = [
    ("(TOTAL : ... ONLY)", [
        re.compile(r"\(\s*TOTAL\b[^)]*\)", re.I),                       # อยู่ในวงเล็บ
        re.compile(r"\bTOTAL\s*:?\s*[A-Z0-9\- ]+?\s+ONLY\b\)?", re.I),   # ไม่มีวงเล็บแต่ลงท้ายด้วย ONLY
    ]),
    FREIGHT_COLLECT_RULE,
    CONTAINER_LINE_RULE,
    ("DESTINATION LOCAL CHARGES / D/O", [
        re.compile(r"DESTINATION\s+LOCAL\s+CHARGES?\s*:?\s*(?:D\s*/\s*O\s*:?[^\n]*)?", re.I),
    ]),
]


# น้ำหนัก + ปริมาตรรวมที่พิมพ์ติดอยู่ในช่อง Description เช่น "SAID TO CONTAIN 1142.860KGM 1.9360M3"
# แอปเทียบสองค่านี้ในหัวข้อ G.W./CBM อยู่แล้ว จึงข้ามในช่อง Description (ใช้เมื่อเปิดตัวเลือกตรวจน้ำหนัก)
_W_UNIT = r"(?:KGS?|KGM|KILOS?|LBS?|MT)"
_V_UNIT = r"(?:CBM|CUM|M3|M\u00b3|M\s*3)"
_NUM = r"\d[\d,]*(?:\.\d+)?"
WEIGHT_VOL_RULE = (
    "น้ำหนัก/CBM รวมที่พิมพ์ในช่อง Description (ตรวจแยกในหัวข้อ G.W. และ CBM แล้ว)",
    [re.compile(
        r"(?:" + _NUM + r"\s*" + _W_UNIT + r"\b[\s,/;&]*" + _NUM + r"\s*" + _V_UNIT + r"\b"
        r"|" + _NUM + r"\s*" + _V_UNIT + r"\b[\s,/;&]*" + _NUM + r"\s*" + _W_UNIT + r"\b)", re.I)],
)


TOTAL_PATS = IGNORE_RULES[0][1]  # ชุดที่ใช้ข้าม "(TOTAL : ... ONLY)" (ใช้กับช่อง Marks ด้วย)
FREIGHT_PAT = BOILERPLATE[2]  # FREIGHT PREPAID
MARKS_NOTE_RULES = [IGNORE_RULES[0], FREIGHT_COLLECT_RULE, CONTAINER_LINE_RULE]  # ข้ามในช่อง Marks และแสดงโน้ต
MARKS_SKIP = list(TOTAL_PATS) + [FREIGHT_PAT] + [p for _, pats in MARKS_NOTE_RULES[1:] for p in pats]


def strip_pats(text, pats):
    text = str(text or "")
    for pat in pats:
        text = pat.sub(" ", text)
    return text


def ignored_labels(*texts, extra_rules=()):
    """คืนชื่อรายการที่ถูกข้าม (มีอยู่ในเอกสารฝั่งใดฝั่งหนึ่ง) ไว้แสดงเป็นโน้ต"""
    joined = "\n".join(str(t or "") for t in texts)
    return [label for label, pats in list(IGNORE_RULES) + list(extra_rules) if any(p.search(joined) for p in pats)]


def strip_boilerplate(text, extra_rules=()):
    """ตัดข้อความมาตรฐานของสายเรือและข้อความที่ตั้งใจข้ามออกก่อนเปรียบเทียบ (ไม่กระทบข้อความที่แสดง)"""
    text = str(text or "")
    for pat in BOILERPLATE + [p for _, pats in list(IGNORE_RULES) + list(extra_rules) for p in pats]:
        text = pat.sub(" ", text)
    return text


# บรรทัดที่เป็น "จำนวนหีบห่อ" ล้วนๆ เช่น "20 BOXES", "TOTAL 15 PALLETS", "( 1 PALLET, 5 BOXES)"
_PKG_UNITS = r"(?:BOX(?:ES)?|CARTONS?|CTNS?|PKGS?|PACKAGES?|PALLETS?|PLTS?|BAGS?|BALES?|DRUMS?|CASES?|CRATES?|ROLLS?|BUNDLES?)"
_PKG_ITEM = r"\d[\d,]*\s*" + _PKG_UNITS
_H = r"[^\S\r\n]"  # ช่องว่างแนวนอนทุกชนิด (รวม NBSP) ไม่รวมการขึ้นบรรทัดใหม่
PKG_LINE = re.compile(
    r"^" + _H + r"*\(?" + _H + r"*(?:TOTAL" + _H + r"*:?" + _H + r"*)?" + _PKG_ITEM
    + r"(?:" + _H + r"*(?:,|&|\+|AND)" + _H + r"*" + _PKG_ITEM + r")*"
    + r"(?:[ \t\u00a0).,]*\r?$|(?=" + _H + r"+(?:SAID\s+TO\s+(?:CONTAIN|BE)|CFS\s*/\s*CFS)))",
    re.I | re.M,
)
_PKG_ITEM_RE = re.compile(r"(\d[\d,]*)\s*(" + _PKG_UNITS + r")", re.I)
_PKG_UNIT_ALIAS = {"BOXES": "BOX", "CTN": "CARTON", "CTNS": "CARTON", "PKG": "PACKAGE", "PKGS": "PACKAGE",
                   "PLT": "PALLET", "PLTS": "PALLET"}
_NUM_WORDS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6, "SEVEN": 7, "EIGHT": 8, "NINE": 9,
              "TEN": 10, "ELEVEN": 11, "TWELVE": 12, "THIRTEEN": 13, "FOURTEEN": 14, "FIFTEEN": 15,
              "SIXTEEN": 16, "SEVENTEEN": 17, "EIGHTEEN": 18, "NINETEEN": 19, "TWENTY": 20}
# "(TOTAL : SIX PACKAGES ONLY)" -> เลขเป็นตัวอักษร
_TOTAL_WORD_RE = re.compile(r"TOTAL\s*:?\s*(" + "|".join(_NUM_WORDS) + r")\s+(" + _PKG_UNITS + r")\b", re.I)


# "ONE PALLET" / "SIX PACKAGES" (ไม่มีคำว่า TOTAL นำหน้า)
_WORD_PKG_RE = re.compile(r"\b(" + "|".join(_NUM_WORDS) + r")\s+(" + _PKG_UNITS + r")\b", re.I)


def _pkg_unit(u):
    u = str(u or "").upper()
    return _PKG_UNIT_ALIAS.get(u, u.rstrip("S")) if u else ""


def _pkg_items(text):
    """คืน [(จำนวน, หน่วย)] ทุกคู่ในข้อความ เช่น '1 PALLET, 5 BOXES' -> [(1,'PALLET'),(5,'BOX')]"""
    items = []
    for m in _PKG_ITEM_RE.finditer(str(text or "")):
        try:
            items.append((Decimal(m.group(1).replace(",", "")), _pkg_unit(m.group(2))))
        except InvalidOperation:
            pass
    return items


def split_pkg(text):
    """แยกบรรทัดจำนวนหีบห่อ (เช่น '20 BOXES', '( 1 PALLET, 5 BOXES)') ออกจาก Description
    คืนค่า (จำนวนหีบห่อหรือ None, ข้อความที่เหลือ) โดยจำนวนหีบห่อคือ (ผลรวม, หน่วย, ข้อความเดิม)"""
    text = str(text or "")
    m = PKG_LINE.search(text)
    if not m:
        return None, text
    items = _pkg_items(m.group(0))
    if not items:
        return None, text
    total = sum(n for n, _ in items)
    units = {u for _, u in items}
    unit = units.pop() if len(units) == 1 else ""
    return (total, unit, m.group(0).strip().strip("() \t")), PKG_LINE.sub(" ", text)


def parse_pkg(s):
    """อ่านจำนวนหีบห่อ -> (ผลรวม, หน่วย) ไม่พบ -> None
    รองรับ '6 PACKAGES', '1 PALLET, 5 BOXES' (รวมเป็น 6), 'TOTAL : SIX PACKAGES ONLY'"""
    s = str(s or "")
    w = _TOTAL_WORD_RE.search(s)
    if w:
        return Decimal(_NUM_WORDS[w.group(1).upper()]), _pkg_unit(w.group(2))
    items = _pkg_items(s)
    if items:
        units = {u for _, u in items}
        return sum(n for n, _ in items), (units.pop() if len(units) == 1 else "")
    w = _WORD_PKG_RE.search(s)
    if w:
        return Decimal(_NUM_WORDS[w.group(1).upper()]), _pkg_unit(w.group(2))
    m = re.search(r"(\d[\d,]*)\s*([A-Za-z]+)?", s)
    if not m:
        return None
    try:
        return Decimal(m.group(1).replace(",", "")), _pkg_unit(m.group(2))
    except InvalidOperation:
        return None


def pkg_text(data):
    """จำนวนหีบห่อของเอกสารหนึ่งฝั่ง: ใช้ช่อง package_count ที่ AI แยกให้
    ถ้าว่างให้หาจาก Description: บรรทัดแบบ '20 BOXES' / '( 1 PALLET, 5 BOXES)' หรือ '(TOTAL : SIX PACKAGES ONLY)'"""
    v = str(data.get("package_count", "") or "").strip()
    if v:
        return v
    desc = data.get("description", "")
    pkg, _ = split_pkg(desc)
    if pkg:
        return pkg[2]
    w = _TOTAL_WORD_RE.search(str(desc or ""))
    return w.group(0) if w else ""


def compare_pkg_field(a, b, left="SI"):
    """เทียบจำนวนหีบห่อเป็นหัวข้อของตัวเอง (ไม่ปนกับ Description)"""
    a, b = str(a or "").strip(), str(b or "").strip()
    if not a or not b:
        return MISS, ["เอกสารฝั่งใดฝั่งหนึ่งไม่ได้ระบุจำนวนหีบห่อ (แต่ละบริษัทใช้ฟอร์มไม่เหมือนกัน ถ้าอีกฝั่งระบุอยู่ให้ดูด้วยตา)"]
    pa, pb = parse_pkg(a), parse_pkg(b)
    if pa is None or pb is None:
        if norm_id(a) == norm_id(b):
            return OK, []
        return NEAR, [f"อ่านจำนวนหีบห่อไม่ได้ ตรวจด้วยตา: {left} **{a}** ↔ B/L **{b}**"]
    if pa[0] != pb[0]:
        return BAD, [f"{left}: **{a}** ↔ B/L: **{b}**"]
    generic = {"", "PACKAGE"}  # PACKAGES เป็นคำรวม ไม่นับว่าหน่วยต่างกัน
    if pa[1] not in generic and pb[1] not in generic and pa[1] != pb[1]:
        return NEAR, [f"จำนวนเท่ากันแต่หน่วยต่างกัน: {left} **{a}** ↔ B/L **{b}**"]
    return OK, []


def mask_ignored(text, strip_pkg=False, only_total=False, extra_rules=()):
    """เหมือน strip_boilerplate แต่แทนที่ด้วยช่องว่างความยาวเท่าเดิม เพื่อให้ตำแหน่งตัวอักษรตรงกับข้อความที่แสดง"""
    text = str(text or "")
    if only_total:
        pats = MARKS_SKIP
    else:
        pats = BOILERPLATE + [p for _, pats_ in list(IGNORE_RULES) + list(extra_rules) for p in pats_] + ([PKG_LINE] if strip_pkg else [])
    for pat in pats:
        text = pat.sub(lambda m: " " * len(m.group()), text)
    return text


def token_spans(text):
    """เหมือน tokens() แต่เก็บตำแหน่งในข้อความต้นฉบับด้วย: [(token, start, end)]"""
    return [
        (m.group().replace(",", "").upper(), m.start(), m.end())
        for m in re.finditer(r"\d+(?:,\d{3})*(?:\.\d+)?|[A-Za-z]+", str(text or ""))
    ]


def _esc(s):
    # ไม่ให้เหลือบรรทัดว่างจริง ไม่งั้น Markdown จะตัดบล็อก HTML ทิ้ง
    return html.escape(s).replace("$", "&#36;").replace("\n", "<br>")


def _mark(text, spans, cls):
    text = str(text or "")
    merged = []
    for s_, e_ in sorted(spans):
        if merged and not re.search(r"[A-Za-z0-9]", text[merged[-1][1]:s_]):
            merged[-1][1] = e_  # คำที่ต่างกันติดกัน รวมเป็นแถบเดียว
        else:
            merged.append([s_, e_])
    out, pos = [], 0
    for s_, e_ in merged:
        out.append(_esc(text[pos:s_]))
        out.append(f'<mark class="{cls}">{_esc(text[s_:e_])}</mark>')
        pos = e_
    out.append(_esc(text[pos:]))
    return "".join(out)


def highlight_diff(a, b, ma, mb, cls="bad"):
    """คืน ((html ฝั่งซ้าย, html ฝั่ง B/L), จำนวนจุดที่ต่าง) ไฮไลต์เฉพาะคำที่ไม่ตรง
    ถ้าไม่มีคำไหนต่างกัน (ต่างแค่เครื่องหมาย) คืน (None, 0)"""
    ta, tb = token_spans(ma), token_spans(mb)
    sm = SequenceMatcher(None, [t[0] for t in ta], [t[0] for t in tb], autojunk=False)
    bad_a, bad_b, n = [], [], 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        n += 1
        bad_a += [(t[1], t[2]) for t in ta[i1:i2]]
        bad_b += [(t[1], t[2]) for t in tb[j1:j2]]
    if not n:
        return None, 0
    return (_mark(a, bad_a, cls), _mark(b, bad_b, cls)), n


def parse_num(s):
    m = re.search(r"\d[\d,]*\.?\d*", str(s or ""))
    if not m:
        return None
    try:
        return Decimal(m.group().replace(",", ""))
    except InvalidOperation:
        return None


def unit_kind(s):
    u = str(s).upper()
    if re.search(r"\b(MT|MTS|TON|TONS|TONNE|TONNES)\b", u):
        return "MT"
    if re.search(r"\bLBS?\b", u):
        return "LB"
    return "KG"


def compare_number(a, b, check_unit=False, left="SI"):
    na, nb = parse_num(a), parse_num(b)
    if na is None or nb is None:
        return MISS, ["ไม่พบตัวเลขในเอกสารฝั่งใดฝั่งหนึ่งหรือทั้งสองฝั่ง (เช็กว่าแคปช่องนี้มาด้วยหรือยัง)"]
    if check_unit and unit_kind(a) != unit_kind(b):
        return BAD, [f"หน่วยต่างกัน: {left} '{a}' ↔ B/L '{b}'"]
    if na == nb:  # เช่น 893.58 = 893.580
        return OK, []
    diff = abs(na - nb)
    notes = [f"{left}: **{na:f}** ↔ B/L: **{nb:f}** (ต่างกัน {diff:f})"]
    if diff / max(abs(na), abs(nb)) <= Decimal("0.001"):
        return NEAR, notes + ["ต่างกันน้อยมาก (ไม่เกิน 0.1%) อาจเป็นการปัดเศษ ตรวจกับเอกสารจริง"]
    return BAD, notes


def compare_name(a, b, left="SI", voyage=False):
    a, b = str(a or "").strip(), str(b or "").strip()
    if voyage:  # ตัดคำนำหน้า V. / VOY ออก เช่น "V.2623N" -> "2623N"
        pat = r"^\s*(?:VOYAGE|VOY|V)(?![A-Z])\.?\s*(?:NO\.?)?\s*"
        a, b = re.sub(pat, "", a, flags=re.I), re.sub(pat, "", b, flags=re.I)
    if not a or not b:
        return MISS, ["ไม่มีข้อมูลในเอกสารฝั่งใดฝั่งหนึ่งหรือทั้งสองฝั่ง (เช็กว่าแคปช่องนี้มาด้วยหรือยัง)"]
    if " ".join(a.upper().split()) == " ".join(b.upper().split()):
        return OK, []
    if norm_id(a) == norm_id(b):
        return NEAR, ["ต่างกันแค่เครื่องหมายหรือช่องว่าง"]
    return BAD, [f"{left}: **{a}** ↔ B/L: **{b}**"]


_NUM_FMTS = ["%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%d/%m/%y"]
_NAME_FMTS = ["%d %b %Y", "%d %B %Y", "%d %b %y", "%b %d %Y", "%B %d %Y"]


def parse_date(text):
    """อ่านวันที่หลายรูปแบบ (20/11/2026, 20-NOV-2026, NOV 20, 2026) ถ้าก้ำกึ่งถือเป็นวัน/เดือน/ปี"""
    t = str(text or "").upper().replace(",", " ")
    t = re.sub(r"(\d)(?:ST|ND|RD|TH)\b", r"\1", t).replace("SEPT", "SEP")
    pats = [
        (r"\d{4}[/.-]\d{1,2}[/.-]\d{1,2}", _NUM_FMTS),
        (r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}", _NUM_FMTS),
        (r"\d{1,2}[ .-][A-Z]{3,9}[ .-]+\d{2,4}", _NAME_FMTS),
        (r"[A-Z]{3,9}[ .-]+\d{1,2}[ .-]+\d{4}", _NAME_FMTS),
    ]
    for pat, fmts in pats:
        m = re.search(pat, t)
        if not m:
            continue
        raw = m.group()
        raw = re.sub(r"[ .-]+", " ", raw) if re.search("[A-Z]", raw) else re.sub(r"[.-]", "/", raw)
        for fmt in fmts:
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                pass
    return None


def compare_date(a, b, left="SI"):
    a, b = str(a or "").strip(), str(b or "").strip()
    if not a or not b:
        return MISS, ["ไม่มีข้อมูลในเอกสารฝั่งใดฝั่งหนึ่งหรือทั้งสองฝั่ง (SI มักยังไม่มีวัน On Board)"]
    da, db = parse_date(a), parse_date(b)
    if da is None or db is None:
        if norm_id(a) == norm_id(b):
            return OK, []
        return NEAR, [f"อ่านรูปแบบวันที่ไม่ได้ ตรวจด้วยตา: {left} **{a}** ↔ B/L **{b}**"]
    if da == db:
        return OK, []
    notes = [f"{left}: **{da:%d/%m/%Y}** ↔ B/L: **{db:%d/%m/%Y}**"]
    if da.day <= 12 and db.day <= 12 and da.day == db.month and da.month == db.day:
        notes.append("วันกับเดือนสลับกัน อาจเป็นต่างรูปแบบ (วัน/เดือน กับ เดือน/วัน) ตรวจกับเอกสารจริง")
    return BAD, notes


def run_compare(si, bl, strict_desc, opts=(), left="SI"):
    items = [
        ("shipping_marks", "Shipping Marks", True),
        ("description", "Description of Goods", strict_desc),
    ]
    results = []
    for key, label, strict in items:
        a, b = si.get(key, ""), bl.get(key, "")
        if key == "description":
            if "pkgs" in opts:  # จำนวนหีบห่อแยกไปเทียบเป็นอีกหัวข้อ ไม่ปนใน Description
                a_cmp, b_cmp = split_pkg(a)[1], split_pkg(b)[1]
            else:
                a_cmp, b_cmp = a, b
            extra = (WEIGHT_VOL_RULE,) if "weights" in opts else ()
            status, notes = compare_field(strip_boilerplate(a_cmp, extra), strip_boilerplate(b_cmp, extra), strict, left)
            ma = mask_ignored(a, "pkgs" in opts, extra_rules=extra)
            mb = mask_ignored(b, "pkgs" in opts, extra_rules=extra)
            skipped = ignored_labels(a, b, extra_rules=extra)
            if skipped:
                notes = list(notes) + [
                    f"ℹ️ ไม่ได้ตรวจข้อความ: {', '.join(skipped)} ตามที่ตั้งค่าไว้ ถ้าต้องการเช็กให้ดูด้วยตา"
                ]
        else:  # Shipping Marks: ข้าม "(TOTAL : ... ONLY)" เช่นกัน
            status, notes = compare_field(strip_pats(a, MARKS_SKIP), strip_pats(b, MARKS_SKIP), strict, left)
            ma, mb = mask_ignored(a, only_total=True), mask_ignored(b, only_total=True)
            skipped = [lb for lb, pats in MARKS_NOTE_RULES if any(p.search(a + "\n" + b) for p in pats)]
            if skipped:
                notes = list(notes) + [f"ℹ️ ไม่ได้ตรวจข้อความ: {', '.join(skipped)} ตามที่ตั้งค่าไว้"]
        hl, n_diff = None, 0
        if status in (BAD, NEAR):
            hl, n_diff = highlight_diff(a, b, ma, mb, "bad" if status == BAD else "warn")
        results.append({"label": label, "si": a, "bl": b, "status": status, "notes": notes,
                        "hl": hl, "n_diff": n_diff})
    if "pkgs" in opts:
        a, b = pkg_text(si), pkg_text(bl)
        status, notes = compare_pkg_field(a, b, left)
        results.append({"label": "จำนวนหีบห่อ (Packages)", "si": a, "bl": b, "status": status, "notes": notes})
    if "weights" in opts:
        for key, label, is_w in [
            ("gross_weight", "Gross Weight (G.W.)", True),
            ("measurement", "Measurement (CBM)", False),
        ]:
            a, b = si.get(key, ""), bl.get(key, "")
            status, notes = compare_number(a, b, is_w, left)
            results.append({"label": label, "si": a, "bl": b, "status": status, "notes": notes})
    if "vessel" in opts:
        for key, label, kind in [
            ("vessel_name", "Vessel Name", "name"),
            ("voyage_no", "Voyage No.", "voyage"),
            ("on_board_date", "On Board Date", "date"),
        ]:
            a, b = si.get(key, ""), bl.get(key, "")
            if kind == "date":
                status, notes = compare_date(a, b, left)
            else:
                status, notes = compare_name(a, b, left, voyage=(kind == "voyage"))
            results.append({"label": label, "si": a, "bl": b, "status": status, "notes": notes})
    if "ids" in opts:
        for key, label, is_cntr in [
            ("container_numbers", "Container No.", True),
            ("seal_numbers", "Seal No.", False),
        ]:
            a, b = si.get(key, []), bl.get(key, [])
            status, notes = compare_ids(a, b, is_cntr, left)
            results.append({"label": label, "si": "\n".join(a), "bl": "\n".join(b),
                            "status": status, "notes": notes})
    return results


def to_excel(results, left="SI"):
    rows = [{
        "หัวข้อ": r["label"], left: r["si"], "B/L": r["bl"],
        "ผลตรวจ": r["status"],
        "จุดที่ต่าง": "; ".join(n.replace("**", "") for n in r["notes"]),
    } for r in results]
    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


# ---------------------------------------------------------------- ตรวจหลายชุด (Batch)
def render_items(items, left):
    """แสดงผลตรวจทีละหัวข้อ (ใช้ร่วมกันทั้งโหมดทีละชุดและหลายชุด)"""
    for r in items:
        with st.container(border=True):
            st.markdown(
                f'<div class="item-head"><span class="item-title">{r["label"]}</span>'
                f'<span class="pill {STATUS_CLS[r["status"]]}">{r["status"]}</span></div>',
                unsafe_allow_html=True,
            )
            hl = r.get("hl")
            if hl:
                n = r.get("n_diff", 0)
                if r["status"] == BAD:
                    tone, msg = "bad", f"❌ ไม่ตรงกัน พบ {n} จุด — ส่วนที่ไฮไลต์สีแดงคือส่วนที่ต่างกัน กรุณาตรวจกับเอกสารจริง"
                else:
                    tone, msg = "warn", f"🟡 ต่างกันเล็กน้อย {n} จุด — ส่วนที่ไฮไลต์สีเหลืองคือส่วนที่ต่างกัน"
                st.markdown(f'<div class="callout {tone}">{msg}</div>', unsafe_allow_html=True)
            a, b = st.columns(2)
            a.caption(left)
            b.caption("B/L")
            if hl:
                a.markdown(f'<div class="diffbox">{hl[0] or "(ว่าง)"}</div>', unsafe_allow_html=True)
                b.markdown(f'<div class="diffbox">{hl[1] or "(ว่าง)"}</div>', unsafe_allow_html=True)
            else:
                a.code(r["si"] or "(ว่าง)", language=None, wrap_lines=True)
                b.code(r["bl"] or "(ว่าง)", language=None, wrap_lines=True)
            for n_ in r["notes"]:
                st.markdown(f"- {n_}")


def _cell(v, join_all=False):
    lines = [ln.strip() for ln in str(v or "").splitlines() if ln.strip()]
    if not lines:
        return '<span class="rt-empty">—</span>'
    if join_all:
        return _esc(", ".join(lines))
    first = lines[0] if len(lines[0]) <= 48 else lines[0][:47] + "…"
    more = f' <span class="rt-more">(+{len(lines) - 1} บรรทัด)</span>' if len(lines) > 1 else ""
    return _esc(first) + more


def result_table(items, left):
    """ตารางเดียวสรุปทุกหัวข้อ ไม่ต้องเลื่อนดูทีละการ์ด"""
    rows = []
    for r in items:
        ids = r["label"] in ("Container No.", "Seal No.")
        rows.append(
            f'<tr class="{ROW_CLS[r["status"]]}"><td class="rt-label">{r["label"]}</td>'
            f'<td class="rt-val">{_cell(r["si"], ids)}</td><td class="rt-val">{_cell(r["bl"], ids)}</td>'
            f'<td class="rt-st"><span class="pill {STATUS_CLS[r["status"]]}">{r["status"]}</span></td></tr>'
        )
    return (
        '<div class="rt-wrap"><table class="rtable"><thead><tr>'
        f'<th>หัวข้อ</th><th>{left}</th><th>B/L</th><th></th></tr></thead><tbody>'
        + "".join(rows) + "</tbody></table></div>"
    )


def render_results(items, left, key="res"):
    """ตารางสรุปทุกหัวข้อไว้บนสุด จากนั้นแสดงการ์ดละเอียดเฉพาะหัวข้อที่ไม่ตรง/ใกล้เคียง"""
    st.markdown(result_table(items, left), unsafe_allow_html=True)
    problems = [r for r in items if r["status"] in (BAD, NEAR)]
    missing = [r["label"] for r in items if r["status"] == MISS]
    if missing:
        st.caption("⚠️ ขาดข้อมูล: " + ", ".join(missing) + " (เอกสารอาจไม่ได้ระบุ หรือยังไม่ได้แคปช่องนี้มา)")
    if problems:
        st.markdown('<div class="sec-title">🔎 จุดที่ต้องตรวจ</div>', unsafe_allow_html=True)
        render_items(problems, left)
    elif not missing:
        st.caption("✅ ไม่พบจุดที่ต้องตรวจเพิ่มเติม")
    oks = [r for r in items if r["status"] == OK]
    if oks and st.checkbox(f"แสดงรายละเอียดหัวข้อที่ตรงกัน ({len(oks)} หัวข้อ)", key=f"{key}_showok"):
        render_items(oks, left)


def overall_status(items):
    """สรุปทั้งชุด: มี ❌ แม้รายการเดียว = ❌, ไม่มี ❌ แต่มี 🟡/⚠️ = 🟡, นอกนั้น ✅"""
    sts = {r["status"] for r in items}
    if BAD in sts:
        return BAD
    if NEAR in sts or MISS in sts:
        return NEAR
    return OK


def set_status(row):
    return ERR if row["error"] else overall_status(row["items"])


def batch_summary_df(rows, left):
    """ตารางสรุป 1 แถว = 1 ชุดเอกสาร"""
    recs = []
    for r in rows:
        rec = {"ชุด": r["name"], "ผลรวม": SET_LABEL[set_status(r)]}
        for s in (OK, NEAR, BAD, MISS):
            rec[s] = None if r["error"] else sum(1 for it in r["items"] if it["status"] == s)
        for it in r["items"]:
            rec[it["label"]] = it["status"]
        rec["หมายเหตุ"] = r["error"] or ("ใช้ผลที่จำไว้" if r.get("from_cache") else "")
        recs.append(rec)
    df = pd.DataFrame(recs)
    count_cols = [c for c in (OK, NEAR, BAD, MISS) if c in df.columns]
    df[count_cols] = df[count_cols].astype("Int64")
    return df


def batch_detail_df(rows, left):
    """ตารางรายละเอียด 1 แถว = 1 หัวข้อของ 1 ชุด"""
    cols = ["ชุด", "หัวข้อ", left, "B/L", "ผลตรวจ", "จุดที่ต่าง"]
    recs = [
        {
            "ชุด": r["name"], "หัวข้อ": it["label"], left: it["si"], "B/L": it["bl"],
            "ผลตรวจ": it["status"],
            "จุดที่ต่าง": "; ".join(n.replace("**", "") for n in it["notes"]),
        }
        for r in rows for it in r["items"]
    ]
    return pd.DataFrame(recs, columns=cols)


def to_excel_batch(rows, left):
    """Excel 2 ชีต: 'สรุป' (1 แถวต่อชุด) และ 'รายละเอียด' (ทุกหัวข้อของทุกชุด)"""
    from openpyxl.styles import Alignment

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        batch_summary_df(rows, left).to_excel(xw, sheet_name="สรุป", index=False)
        batch_detail_df(rows, left).to_excel(xw, sheet_name="รายละเอียด", index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                longest = max(
                    (max((len(line) for line in str(c.value or "").split("\n")), default=0) for c in col),
                    default=0,
                )
                ws.column_dimensions[col[0].column_letter].width = min(max(longest + 2, 10), 60)
                for c in col:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
    return buf.getvalue()


def batch_inputs(left, n, use_crop):
    """วาดช่องรับภาพของแต่ละชุด คืนค่า list ของ {name, si, bl}"""
    sets = []
    left_key = "si" if left == "SI" else "mbl"
    for i in range(n):
        with st.expander(f"📁 ชุดที่ {i + 1}", expanded=(i == 0)):
            name = st.text_input(
                "ชื่อชุด / เลขที่งาน (ไม่บังคับ)", key=f"batch_name_{i}",
                placeholder=f"ถ้าเว้นว่างจะใช้ 'ชุดที่ {i + 1}'",
            )
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f'<div class="doc-head">📄 {LEFT_TITLES[left]}</div>', unsafe_allow_html=True)
                si_imgs = image_input(left, f"b{i}_{left_key}", use_crop)
            with c2:
                st.markdown('<div class="doc-head">📄 Bill of Lading (B/L)</div>', unsafe_allow_html=True)
                bl_imgs = image_input("BL", f"b{i}_bl", use_crop)
        sets.append({"name": name.strip() or f"ชุดที่ {i + 1}", "si": si_imgs, "bl": bl_imgs})
    return sets


def run_batch(sets, left, api_key, model, opts, strict_desc):
    """ตรวจทีละชุดตามลำดับ (ไม่ยิง API ข้ามชุดพร้อมกัน เพื่อไม่ให้โควตาฟรีเต็ม) ชุดที่พลาดไม่ทำให้ชุดอื่นหยุด"""
    rows = []
    t0 = time.perf_counter()
    todo = [s for s in sets if s["si"] or s["bl"]]  # ข้ามชุดที่ว่างเปล่า
    bar = st.progress(0.0, text="เริ่มตรวจ...")
    for idx, s in enumerate(todo, 1):
        bar.progress((idx - 1) / len(todo), text=f"กำลังตรวจ {s['name']} ({idx}/{len(todo)})...")
        row = {"name": s["name"], "items": [], "error": "", "from_cache": False}
        try:
            if not s["si"] or not s["bl"]:
                missing = left if not s["si"] else "B/L"
                raise Exception(f"ขาดภาพฝั่ง {missing} (ชุดนี้ไม่ได้ถูกตรวจ)")
            si_data, bl_data, cached = extract_both(
                s["si"], s["bl"], api_key.strip(), model.strip(), opts, LEFT_TYPES[left]
            )
            row["items"] = run_compare(si_data, bl_data, strict_desc, opts, left)
            row["from_cache"] = cached
        except Exception as e:
            row["error"] = str(e)
        rows.append(row)
    bar.progress(1.0, text="ตรวจครบแล้ว")
    return {"rows": rows, "left": left, "elapsed": time.perf_counter() - t0}


def render_batch_results(batch):
    rows, left = batch["rows"], batch["left"]
    sts = [set_status(r) for r in rows]
    counts = {s: sts.count(s) for s in (OK, NEAR, BAD, ERR)}
    total = len(rows)
    if counts[BAD]:
        tone, msg = "bad", f"พบ {counts[BAD]} ชุดที่มีจุดไม่ตรงกัน จากทั้งหมด {total} ชุด กรุณาตรวจก่อนยืนยันเอกสาร"
    elif counts[NEAR] or counts[ERR]:
        tone, msg = "warn", (
            f"ไม่พบชุดที่ไม่ตรงกันชัดเจน แต่มี {counts[NEAR] + counts[ERR]} ชุดที่ควรตรวจซ้ำหรืออ่านไม่สำเร็จ"
        )
    else:
        tone, msg = "ok", f"ทุกชุด ({total} ชุด) ตรงกัน (ตามที่ AI อ่านได้)"

    st.markdown('<div class="sec-title">📊 สรุปผลการตรวจหลายชุด</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="banner {tone}"><span>{msg}</span>'
        f'<span class="banner-time">⏱️ {batch.get("elapsed", 0):.1f} วินาที</span></div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(4)
    for col, s_, cls in zip(cols, [OK, NEAR, BAD, ERR], ["ok", "near", "bad", "miss"]):
        col.markdown(
            f'<div class="stat {cls}"><div class="stat-n">{counts[s_]}</div>'
            f'<div class="stat-l">{SET_LABEL[s_]}</div></div>',
            unsafe_allow_html=True,
        )
    st.write("")
    st.dataframe(batch_summary_df(rows, left), use_container_width=True, hide_index=True)
    st.caption("⚠️ AI อ่านภาพอาจพลาดตัวเลขได้ กรุณาเทียบรายละเอียดด้านล่างกับเอกสารจริงก่อนยืนยันเสมอ")

    st.markdown('<div class="sec-title">🔎 รายละเอียดแต่ละชุด</div>', unsafe_allow_html=True)
    for i, (r, s_) in enumerate(zip(rows, sts)):
        with st.expander(f"{SET_LABEL[s_]} · {r['name']}", expanded=s_ in (BAD, ERR)):
            if r["error"]:
                st.error(r["error"])
            else:
                render_results(r["items"], left, f"batch{i}")

    st.download_button(
        "⬇️ ดาวน์โหลดผลทุกชุดเป็น Excel",
        data=to_excel_batch(rows, left),
        file_name="doc_check_batch_result.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def batch_page(mode, left, api_key, model, opts, strict_desc, use_crop):
    if mode == DEMO_MODE:
        st.info("โหมดตรวจหลายชุดใช้ได้เฉพาะ 'ใช้ AI อ่านภาพเอกสาร' กรุณาเปลี่ยนโหมดที่แถบซ้าย")
        return
    st.info(
        f"ตรวจได้ครั้งละหลายชุด ชุดละ 1 คู่ ({left} + B/L) แคปเฉพาะช่องเหมือนโหมดปกติ "
        "ชุดที่เคยอ่านแล้วและภาพไม่เปลี่ยน ระบบใช้ผลที่จำไว้ ไม่เสียโควตา AI ซ้ำ"
    )
    n = st.number_input("จำนวนชุดเอกสาร", min_value=1, max_value=MAX_BATCH, value=3, step=1, key="batch_n")
    sets = batch_inputs(left, int(n), use_crop)
    confirmed = st.checkbox(
        "ฉันยืนยันว่าภาพทุกชุดมีเฉพาะ Marks และ Description "
        "(ไม่มีชื่อ/ที่อยู่ Shipper, Consignee, Notify)",
        key="batch_confirm",
    )
    if st.button("🔍 เริ่มตรวจทุกชุด", type="primary", use_container_width=True, key="batch_run"):
        if not any(s["si"] and s["bl"] for s in sets):
            st.warning("ยังไม่มีชุดไหนที่มีภาพครบทั้งสองฝั่ง")
        elif not confirmed:
            st.warning("กรุณาติ๊กยืนยันว่าภาพมีเฉพาะส่วนที่ต้องการแล้ว")
        elif not api_key:
            st.warning("กรุณาใส่ Gemini API Key ที่แถบซ้าย")
        else:
            st.session_state["batch_result"] = run_batch(sets, left, api_key, model, opts, strict_desc)

    batch = st.session_state.get("batch_result")
    if batch:
        render_batch_results(batch)


# ---------------------------------------------------------------- หน้าจอ
with st.sidebar:
    st.radio("ธีมหน้าจอ", [LIGHT_LABEL, DARK_LABEL], horizontal=True,
             key="theme_mode", on_change=_save_theme)
    st.header("⚙️ ตั้งค่า")
    mode = st.radio("โหมดการทำงาน", [AI_MODE, DEMO_MODE])
    api_key, model = "", "gemini-3.5-flash-lite"
    if mode == AI_MODE:
        try:
            api_key = st.secrets.get("GEMINI_API_KEY", "")
        except Exception:
            api_key = ""
        if not api_key:
            api_key = st.text_input("Gemini API Key", type="password")
        model = st.text_input(
            "ชื่อ Model", value=model,
            help="ฟรี: gemini-3.5-flash-lite (โควตาต่อวันเยอะ แนะนำ) "
                 "หรือ gemini-3.8-flash (แม่นกว่าแต่โควตาต่อวันน้อย)",
        )
    st.divider()
    st.markdown("**รายการที่ตรวจเพิ่ม**")
    with_pkgs = st.checkbox(
        "จำนวนหีบห่อ", value=True,
        help="แยกจำนวนหีบห่อ (เช่น 20 BOXES) ออกจาก Description แล้วเทียบกันเป็นอีกหัวข้อ "
             "เพราะแต่ละบริษัทวางตำแหน่งไม่เหมือนกัน")
    with_weights = st.checkbox(
        "น้ำหนัก (G.W.) และ CBM", value=True,
        help="ต้องแคปช่อง Gross Weight / Measurement มาด้วย ใช้กับโหมด AI เท่านั้น")
    with_vessel = st.checkbox(
        "ชื่อเรือ/Voyage และวัน On Board", value=True,
        help="ต้องแคปช่องชื่อเรือและตราประทับ Shipped on Board มาด้วย (SI มักไม่มีวัน On Board)")
    with_ids = st.checkbox(
        "เบอร์ตู้/Seal (ทดลอง)", value=False,
        help="ต้องแคปช่อง Container/Seal มาด้วย ใช้กับโหมด AI เท่านั้น")
    st.divider()
    st.markdown("**ตัวเลือกอื่นๆ**")
    strict_desc = st.checkbox("Description ตรวจเข้มงวด", value=False,
                              help="เปิดแล้วต่างกันแม้นิดเดียวก็ขึ้น ❌")
    use_crop = st.checkbox("ครอปภาพเพิ่มในแอป", value=False,
                           help="เปิดเมื่อแคปมาทั้งหน้า ถ้าแคปเฉพาะช่องมาแล้วปิดไว้ได้")
    opts = tuple(
        o for o, on in (("pkgs", with_pkgs), ("weights", with_weights), ("vessel", with_vessel), ("ids", with_ids)) if on
    ) if mode == AI_MODE else ()

st.markdown(
    """
    <div class="hero">
      <div class="hero-icon">🚢</div>
      <div>
        <div class="hero-title">ตรวจสอบ<span>เอกสารส่งออกทางเรือ</span></div>
        <div class="hero-sub">เทียบ SI / MB/L กับ B/L ด้วย AI: Marks, Description, น้ำหนัก/CBM, ชื่อเรือ/On Board และเบอร์ตู้/Seal</div>
      </div>
      <div class="hero-credit">
        <div class="logo-chip"><img src="data:image/png;base64,__LOGO__" alt="SPU LAS"></div>
        <div class="credit-text">__CREDIT__</div>
      </div>
    </div>
    """.replace("__LOGO__", LOGO_B64).replace("__CREDIT__", CREDIT_TEXT),
    unsafe_allow_html=True,
)
with st.container(border=True):
    view = st.radio("รูปแบบการตรวจ", [SINGLE_VIEW, BATCH_VIEW], horizontal=True)
    left = st.radio("เลือกเอกสารฝั่งซ้ายที่ใช้เทียบกับ B/L", ["SI", "MB/L"], horizontal=True)

if view == BATCH_VIEW:
    batch_page(mode, left, api_key.strip(), model, opts, strict_desc, use_crop)
    st.stop()  # ไม่ต้องวาดหน้าตรวจทีละชุดต่อ

si_imgs, bl_imgs, confirmed = [], [], True

if mode == DEMO_MODE:
    st.info("โหมดทดลอง: พิมพ์/แก้ข้อความเอง ไม่ใช้ AI และไม่ส่งข้อมูลออกนอกเครื่อง")
    c1, c2 = st.columns(2)
    with c1:
        si_marks = st.text_area(f"Shipping Marks ({left})", DEMO_SI["shipping_marks"], height=140)
        si_desc = st.text_area(f"Description of Goods ({left})", DEMO_SI["description"], height=160)
    with c2:
        bl_marks = st.text_area("Shipping Marks (B/L)", DEMO_BL["shipping_marks"], height=140)
        bl_desc = st.text_area("Description of Goods (B/L)", DEMO_BL["description"], height=160)
else:
    st.info(
        "แคปเฉพาะช่อง **Marks, Description, Gross Weight/Measurement** และ **ชื่อเรือ/วัน On Board** "
        "(ถ้าเปิดตรวจ) ด้วย Win + Shift + S "
        "แล้วกดปุ่มวางภาพ ระบบจะส่งเฉพาะภาพนี้ให้ AI อ่าน"
    )
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown(f'<div class="doc-head">📄 {LEFT_TITLES[left]}</div>', unsafe_allow_html=True)
            si_imgs = image_input(left, "si" if left == "SI" else "mbl", use_crop)
    with c2:
        with st.container(border=True):
            st.markdown('<div class="doc-head">📄 Bill of Lading (B/L)</div>', unsafe_allow_html=True)
            bl_imgs = image_input("BL", "bl", use_crop)

    confirmed = st.checkbox(
        "ฉันยืนยันว่าภาพที่วางมีเฉพาะ Marks และ Description "
        "(ไม่มีชื่อ/ที่อยู่ Shipper, Consignee, Notify)"
    )

if st.button("🔍 เริ่มตรวจสอบ", type="primary", use_container_width=True):
    try:
        t0 = time.perf_counter()
        from_cache = False
        if mode == DEMO_MODE:
            si_data = {"shipping_marks": si_marks, "description": si_desc}
            bl_data = {"shipping_marks": bl_marks, "description": bl_desc}
        else:
            if not si_imgs or not bl_imgs:
                st.warning("กรุณาอัปโหลดและครอปภาพให้ครบทั้งสองฝั่ง")
                st.stop()
            if not confirmed:
                st.warning("กรุณาติ๊กยืนยันว่าครอปเฉพาะส่วนที่ต้องการแล้ว")
                st.stop()
            if not api_key:
                st.warning("กรุณาใส่ Gemini API Key ที่แถบซ้าย")
                st.stop()
            with st.spinner(f"กำลังให้ Gemini AI อ่าน {left} และ B/L พร้อมกัน..."):
                si_data, bl_data, from_cache = extract_both(
                    si_imgs, bl_imgs, api_key.strip(), model.strip(), opts, LEFT_TYPES[left]
                )

        st.session_state["result"] = {
            "items": run_compare(si_data, bl_data, strict_desc, opts, left),
            "left": left,
            "elapsed": time.perf_counter() - t0,
            "from_cache": from_cache,
        }
    except Exception as e:
        st.error(f"เกิดข้อผิดพลาด: {e}")

res = st.session_state.get("result")
if res:
    items = res["items"]
    res_left = res.get("left", "SI")
    counts = {st_: sum(1 for r in items if r["status"] == st_) for st_ in (OK, NEAR, BAD, MISS)}
    if counts[BAD]:
        tone, msg = "bad", f"พบจุดที่ไม่ตรงกัน {counts[BAD]} รายการ กรุณาตรวจสอบก่อนยืนยันเอกสาร"
    elif counts[NEAR] or counts[MISS]:
        tone, msg = "warn", "ไม่พบจุดที่ไม่ตรงกันชัดเจน แต่มีรายการที่ควรตรวจซ้ำ"
    else:
        tone, msg = "ok", "ทุกรายการตรงกัน (ตามที่ AI อ่านได้)"
    note = " (ใช้ผลที่จำไว้)" if res.get("from_cache") else ""

    st.markdown('<div class="sec-title">📊 ผลการตรวจ</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="banner {tone}"><span>{msg}</span>'
        f'<span class="banner-time">⏱️ {res.get("elapsed", 0):.1f} วินาที{note}</span></div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(4)
    for col, st_, cls in zip(cols, [OK, NEAR, BAD, MISS], ["ok", "near", "bad", "miss"]):
        col.markdown(
            f'<div class="stat {cls}"><div class="stat-n">{counts[st_]}</div>'
            f'<div class="stat-l">{st_}</div></div>',
            unsafe_allow_html=True,
        )
    st.caption("⚠️ AI อ่านภาพอาจพลาดตัวเลขได้ กรุณาเทียบข้อความด้านล่างกับเอกสารจริงก่อนยืนยันเสมอ")

    render_results(items, res_left, "single")

    st.download_button(
        "⬇️ ดาวน์โหลดผลเป็น Excel",
        data=to_excel(items, res_left),
        file_name="doc_check_result.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
