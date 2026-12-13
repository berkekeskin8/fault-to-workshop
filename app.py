"""Fault-to-Workshop: find the nearest workshop that can fix a car fault code.

All data is fictional and created for testing.
"""

import html
import sqlite3
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "workshop.db"
REPO_URL = "https://github.com/berkekeskin8/fault-to-workshop"

# Default user position: Efeler, Aydın (demo value)
DEFAULT_LAT = 37.8450
DEFAULT_LON = 27.8400

URGENCY_LABEL = {"high": "High urgency", "medium": "Medium urgency", "low": "Low urgency"}


# ---------- Data ----------

def build_database():
    """Create workshop.db from schema.sql and seed.sql if it does not exist yet."""
    if DB_PATH.exists():
        return
    conn = sqlite3.connect(DB_PATH)
    conn.executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
    conn.executescript((BASE_DIR / "seed.sql").read_text(encoding="utf-8"))
    conn.close()


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points (haversine formula)."""
    earth_radius_km = 6371
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return 2 * earth_radius_km * asin(sqrt(a))


def find_workshops(conn, code, brand, lat, lon):
    """Workshops that have the specialty the fault code needs and serve the brand."""
    query = """
        SELECT w.name, w.address, w.latitude, w.longitude
        FROM fault_code f
        JOIN has_specialty h ON h.specialty_name = f.specialty_name
        JOIN workshop w      ON w.workshop_id    = h.workshop_id
        JOIN serves_brand sb ON sb.workshop_id   = w.workshop_id
        WHERE f.code = :code
          AND sb.brand_name = :brand
        ORDER BY (w.latitude - :lat) * (w.latitude - :lat)
               + ((w.longitude - :lon) * 0.79) * ((w.longitude - :lon) * 0.79)
    """
    rows = conn.execute(query, {"code": code, "brand": brand, "lat": lat, "lon": lon}).fetchall()
    return [
        {
            "name": name,
            "address": address,
            "km": distance_km(lat, lon, w_lat, w_lon),
            "lat": w_lat,
            "lon": w_lon,
        }
        for name, address, w_lat, w_lon in rows
    ]


# ---------- Styling ----------

CSS = """
<style>
.block-container {padding-top: 2.5rem; max-width: 760px;}
.fw-hero h1 {font-size: 2.3rem; margin-bottom: 0.1rem;}
.fw-sub {color: #9AA0AA; margin-bottom: 0.6rem;}
.fw-pill {display: inline-block; padding: 2px 10px; border-radius: 999px;
          font-size: 0.75rem; font-weight: 600; letter-spacing: 0.04em;
          background: #2A2414; color: #F5A623; border: 1px solid #F5A62355;}
.fw-card {background: #1A1D24; border: 1px solid #2A2F3A; border-radius: 14px;
          padding: 18px 20px; margin: 10px 0;}
.fw-fault-top {display: flex; align-items: center; justify-content: space-between; gap: 12px;}
.fw-code {font-family: ui-monospace, Menlo, monospace; font-size: 1.9rem;
          font-weight: 700; letter-spacing: 0.06em;}
.fw-desc {font-size: 1.05rem; margin: 4px 0 10px 0;}
.fw-need {color: #9AA0AA; font-size: 0.92rem;}
.fw-need b {color: #E6E8EC;}
.fw-badge {display: inline-block; padding: 3px 12px; border-radius: 999px;
           font-size: 0.8rem; font-weight: 700; white-space: nowrap;}
.fw-high   {background: #3A1517; color: #FF6B6B; border: 1px solid #FF6B6B66;}
.fw-medium {background: #3A2C10; color: #F5A623; border: 1px solid #F5A62366;}
.fw-low    {background: #12283A; color: #5AB0FF; border: 1px solid #5AB0FF66;}
.fw-ws {display: flex; align-items: center; gap: 16px;}
.fw-rank {width: 34px; height: 34px; border-radius: 50%; background: #F5A623;
          color: #0F1115; font-weight: 800; display: flex; align-items: center;
          justify-content: center; flex-shrink: 0;}
.fw-ws-main {flex: 1;}
.fw-ws-name {font-weight: 700; font-size: 1.05rem;}
.fw-ws-meta {color: #9AA0AA; font-size: 0.88rem;}
.fw-km {text-align: right; font-weight: 700; font-size: 1.25rem; white-space: nowrap;}
.fw-km span {display: block; color: #9AA0AA; font-size: 0.75rem; font-weight: 500;}
.fw-empty {text-align: center; padding: 28px 20px;}
.fw-empty-title {font-weight: 700; font-size: 1.1rem; margin-bottom: 4px;}
.fw-footer {color: #6B717C; font-size: 0.8rem; text-align: center; margin-top: 2.5rem;}
.fw-footer a {color: #9AA0AA;}
</style>
"""


def fault_card(code, description, urgency, specialty):
    return f"""
    <div class="fw-card">
      <div class="fw-fault-top">
        <div class="fw-code">{html.escape(code)}</div>
        <div class="fw-badge fw-{urgency}">{URGENCY_LABEL[urgency]}</div>
      </div>
      <div class="fw-desc">{html.escape(description)}</div>
      <div class="fw-need">Needs a workshop with <b>{html.escape(specialty)}</b> specialty</div>
    </div>
    """


def workshop_card(rank, ws, specialty, brand):
    return f"""
    <div class="fw-card fw-ws">
      <div class="fw-rank">{rank}</div>
      <div class="fw-ws-main">
        <div class="fw-ws-name">{html.escape(ws["name"])}</div>
        <div class="fw-ws-meta">{html.escape(ws["address"])} · {html.escape(specialty)} · {html.escape(brand)}</div>
      </div>
      <div class="fw-km">{ws["km"]:.1f} km<span>away</span></div>
    </div>
    """


# ---------- Page ----------

st.set_page_config(page_title="Fault-to-Workshop", page_icon="🔧", layout="centered")
st.markdown(CSS, unsafe_allow_html=True)

build_database()
conn = get_connection()

st.markdown(
    """
    <div class="fw-hero">
      <span class="fw-pill">DEMO · FICTIONAL DATA</span>
      <h1>🔧 Fault-to-Workshop</h1>
      <div class="fw-sub">Enter your car's fault code and brand. Get the nearest workshop that can fix it.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# code -> (description, urgency, specialty)
fault_info = {
    code: (description, urgency, specialty)
    for code, description, urgency, specialty in conn.execute(
        "SELECT code, description, urgency, specialty_name FROM fault_code ORDER BY code"
    )
}
brands = [row[0] for row in conn.execute("SELECT name FROM brand ORDER BY name")]
codes = list(fault_info)

col_code, col_brand = st.columns([3, 2])
with col_code:
    # Start with a combination that has a result, so the first view is not empty
    code = st.selectbox(
        "Fault code",
        codes,
        index=codes.index("P0562"),
        format_func=lambda c: f"{c} – {fault_info[c][0]}",
    )
with col_brand:
    brand = st.selectbox("Car brand", brands, index=brands.index("Fiat"))

with st.expander("📍 Your location"):
    col_lat, col_lon = st.columns(2)
    lat = col_lat.number_input("Latitude", value=DEFAULT_LAT, format="%.4f")
    lon = col_lon.number_input("Longitude", value=DEFAULT_LON, format="%.4f")

description, urgency, specialty = fault_info[code]
st.markdown(fault_card(code, description, urgency, specialty), unsafe_allow_html=True)

results = find_workshops(conn, code, brand, lat, lon)

if not results:
    st.markdown(
        f"""
        <div class="fw-card fw-empty">
          <div class="fw-empty-title">No matching workshop nearby</div>
          <div class="fw-need">No workshop handles <b>{html.escape(specialty)}</b> for
          <b>{html.escape(brand)}</b> in this area. Try another brand or location.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
else:
    st.subheader(f"Nearest workshops ({len(results)})")
    for rank, ws in enumerate(results, start=1):
        st.markdown(workshop_card(rank, ws, specialty, brand), unsafe_allow_html=True)

    # Map: you in blue, workshops in amber.
    # size is a radius in metres; zoom 14 shows a few km across.
    points = pd.DataFrame(
        [{"lat": lat, "lon": lon, "color": "#5AB0FF", "size": 40}]
        + [{"lat": ws["lat"], "lon": ws["lon"], "color": "#F5A623", "size": 60}
           for ws in results]
    )
    st.map(points, latitude="lat", longitude="lon", color="color", size="size", zoom=14)
    st.caption("🔵 You  ·  🟠 Workshops")

st.markdown(
    f"""
    <div class="fw-footer">
      Built with Python, SQLite and Streamlit · All data is fictional ·
      <a href="{REPO_URL}" target="_blank">Source on GitHub</a>
    </div>
    """,
    unsafe_allow_html=True,
)

conn.close()
