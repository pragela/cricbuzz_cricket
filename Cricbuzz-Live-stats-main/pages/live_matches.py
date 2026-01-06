import os
import time
from datetime import datetime

import requests
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv, find_dotenv

# =============================================================================
# ENV CONFIG
# =============================================================================
load_dotenv(find_dotenv(), override=False)

DEFAULT_HOST = "cricbuzz-cricket.p.rapidapi.com"

def get_cfg():
    api_key = os.getenv("RAPIDAPI_KEY", "").strip()
    api_host = os.getenv("RAPIDAPI_HOST", DEFAULT_HOST).strip() or DEFAULT_HOST
    return api_key, api_host

def get_headers():
    api_key, api_host = get_cfg()
    if not api_key:
        return None, None, None

    # 🔴 FIX: RapidAPI headers MUST be lowercase
    headers = {
        "x-rapidapi-key": api_key,
        "x-rapidapi-host": api_host
    }
    base_url = f"https://{api_host}"
    return headers, base_url, api_key

# =============================================================================
# MATCH TYPE MAP (CRITICAL FIX)
# =============================================================================
MATCH_TYPE_MAP = {
    "live": "live",
    "recent": "recent",
    "upcoming": "preview"   # 🔴 Cricbuzz uses "preview", NOT "upcoming"
}

# =============================================================================
# API CALLS
# =============================================================================
@st.cache_data(ttl=300)
def api_matches(base_url, headers, match_type):
    url = f"{base_url}/matches/v1/{match_type}"
    r = requests.get(url, headers=headers, timeout=12)
    return r.status_code, (r.json() if r.content else {})

@st.cache_data(ttl=300)
def api_scorecard(base_url, headers, match_id):
    r = requests.get(f"{base_url}/mcenter/v1/{match_id}/scard", headers=headers, timeout=12)
    return r.status_code, (r.json() if r.content else {})

@st.cache_data(ttl=300)
def api_match_info(base_url, headers, match_id):
    r = requests.get(f"{base_url}/mcenter/v1/{match_id}", headers=headers, timeout=12)
    return r.status_code, (r.json() if r.content else {})

# =============================================================================
# HELPERS
# =============================================================================
def safe_num(v, default=0):
    try:
        return float(v)
    except Exception:
        return default

def innings_header(title, runs, wkts, overs):
    st.markdown(
        f"""
        <div style="background:#0ea5e9;color:white;padding:12px;border-radius:10px;margin-top:10px;">
            <b>{title}</b> — {runs}/{wkts} ({overs})
        </div>
        """,
        unsafe_allow_html=True
    )

# =============================================================================
# VISUAL SECTIONS
# =============================================================================
def show_batting(batsmen, title):
    if not batsmen:
        st.info("No batting data.")
        return

    df = pd.DataFrame(batsmen)
    st.dataframe(df, use_container_width=True, hide_index=True)

    fig = px.bar(
        df, x="Runs", y="Batsman", orientation="h",
        title=f"Runs Scored — {title}"
    )
    st.plotly_chart(fig, use_container_width=True)

def show_bowling(bowlers, title):
    if not bowlers:
        st.info("No bowling data.")
        return

    df = pd.DataFrame(bowlers)
    st.dataframe(df, use_container_width=True, hide_index=True)

    fig = px.bar(
        df, x="Wickets", y="Bowler", orientation="h",
        title=f"Wickets Taken — {title}"
    )
    st.plotly_chart(fig, use_container_width=True)

# =============================================================================
# MATCH DETAILS
# =============================================================================
def show_match_details(match_id, headers, base_url):
    code, data = api_scorecard(base_url, headers, match_id)

    if code != 200 or not data:
        st.warning("Scorecard not available.")
        return

    innings_list = data.get("scorecard", [])

    for inn in innings_list:
        title = inn.get("batTeamName", "Innings")
        runs = inn.get("score", 0)
        wkts = inn.get("wickets", 0)
        overs = inn.get("overs", 0)

        innings_header(title, runs, wkts, overs)

        batsmen = []
        for b in inn.get("batsman", []):
            batsmen.append({
                "Batsman": b.get("name"),
                "Runs": safe_num(b.get("runs")),
                "Balls": safe_num(b.get("balls")),
                "4s": safe_num(b.get("fours")),
                "6s": safe_num(b.get("sixes")),
                "SR": safe_num(b.get("strkrate")),
                "Status": b.get("outdec")
            })
        show_batting(batsmen, title)

        bowlers = []
        for bw in inn.get("bowler", []):
            bowlers.append({
                "Bowler": bw.get("name"),
                "Overs": safe_num(bw.get("overs")),
                "Runs": safe_num(bw.get("runs")),
                "Wickets": safe_num(bw.get("wickets")),
                "Economy": safe_num(bw.get("economy"))
            })
        show_bowling(bowlers, title)

# =============================================================================
# MATCH CARDS
# =============================================================================
def show_match_card(match_info, match_score, headers, base_url):
    match_id = match_info.get("matchId")
    team1 = match_info.get("team1", {}).get("teamName", "Team 1")
    team2 = match_info.get("team2", {}).get("teamName", "Team 2")
    status = match_info.get("status", "—")
    venue = match_info.get("venueInfo", {}).get("ground", "—")

    st.markdown(
        f"""
        <div style="border:1px solid #ddd;padding:15px;border-radius:10px;margin-bottom:10px;">
            <h4>{team1} vs {team2}</h4>
            <p>🏟 {venue}</p>
            <p><b>Status:</b> {status}</p>
        </div>
        """,
        unsafe_allow_html=True
    )

    if st.button("📊 View Details", key=f"btn_{match_id}"):
        show_match_details(match_id, headers, base_url)

# =============================================================================
# PAGE RENDERING
# =============================================================================
def render_matches(data, headers, base_url):
    for tm in data.get("typeMatches", []):
        for sm in tm.get("seriesMatches", []):
            if "seriesAdWrapper" not in sm:
                continue
            series = sm["seriesAdWrapper"]
            st.subheader(series.get("seriesName", "Series"))
            for m in series.get("matches", []):
                show_match_card(
                    m.get("matchInfo", {}),
                    m.get("matchScore", {}),
                    headers,
                    base_url
                )

# =============================================================================
# MAIN
# =============================================================================
def main():
    st.set_page_config(page_title="Live Matches", layout="wide")
    st.title("🏏 Live Cricket Matches")

    headers, base_url, api_key = get_headers()

    st.sidebar.subheader("API")
    if not api_key:
        st.sidebar.error("RAPIDAPI_KEY missing in .env")
        st.stop()
    else:
        st.sidebar.success("Key loaded from .env")
        st.sidebar.write(f"Host: `{base_url.replace('https://','')}`")

    label = st.radio(
        "Select Match Status:",
        ("live", "recent", "upcoming"),
        format_func=lambda x: x.capitalize(),
        horizontal=True
    )

    match_type = MATCH_TYPE_MAP[label]

    if st.button("🔄 Refresh"):
        st.cache_data.clear()
        st.rerun()

    with st.spinner("Loading matches..."):
        code, data = api_matches(base_url, headers, match_type)

    if code == 200:
        render_matches(data, headers, base_url)
    elif code == 401:
        st.error("Invalid API Key (401)")
    elif code == 429:
        st.error("Rate limit exceeded (429)")
    else:
        st.error(f"Failed to fetch matches. HTTP {code}")

if __name__ == "__main__":
    main()
