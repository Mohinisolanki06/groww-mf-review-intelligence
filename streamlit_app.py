from __future__ import annotations

import html
import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from backend.engine import DEFAULT_REVIEWS_CSV, run_intelligence_pipeline
from backend.mcp_tools import (
    MCP_TOOL_SCHEMAS,
    execute_approved_mcp,
    get_persisted_state,
    prepare_mcp_proposals,
)

st.set_page_config(
    page_title="Groww Product & Support Pulse",
    page_icon="🟢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Modern Light Fintech CSS + Animations
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');

      html, body, [class*="css"] {
        font-family: 'Inter', system-ui, -apple-system, sans-serif;
        color: #0F172A;
      }
      h1, h2, h3, .brand-title {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
      }

      /* Hide default Streamlit chrome for a clean SaaS header */
      header[data-testid="stHeader"],
      [data-testid="stToolbar"],
      [data-testid="stDecoration"],
      [data-testid="stStatusWidget"],
      #MainMenu,
      footer {
        display: none !important;
        height: 0 !important;
      }

      /* Clean canvas & spacing */
      .stApp {
        background: radial-gradient(circle at 12% 0%, rgba(0,208,156,0.08) 0%, transparent 42%),
                    radial-gradient(circle at 90% 8%, rgba(83,103,255,0.07) 0%, transparent 38%),
                    #F4F7FA;
      }
      .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1280px;
      }

      /* Keyframe animations */
      @keyframes fadeSlideUp {
        0% { opacity: 0; transform: translateY(14px); }
        100% { opacity: 1; transform: translateY(0); }
      }
      @keyframes livePulse {
        0% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0.55); }
        70% { box-shadow: 0 0 0 8px rgba(0, 208, 156, 0); }
        100% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0); }
      }
      @keyframes shimmerBar {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
      }

      .anim-card {
        animation: fadeSlideUp 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
      }
      .anim-delay-1 { animation-delay: 0.05s; }
      .anim-delay-2 { animation-delay: 0.12s; }
      .anim-delay-3 { animation-delay: 0.19s; }
      .anim-delay-4 { animation-delay: 0.26s; }

      .live-dot {
        display: inline-block;
        width: 9px;
        height: 9px;
        border-radius: 50%;
        background: #00D09C;
        animation: livePulse 2s infinite;
        margin-right: 6px;
      }

      /* Top Executive Hero */
      .exec-header {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 20px;
        padding: 1.25rem 1.5rem;
        box-shadow: 0 10px 30px -15px rgba(15, 23, 42, 0.09);
        margin-bottom: 1rem;
      }
      .groww-logo-box {
        width: 44px;
        height: 44px;
        flex-shrink: 0;
        border-radius: 13px;
        background: linear-gradient(135deg, #00D09C 0%, #5367FF 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 20px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 8px 18px -6px rgba(0, 208, 156, 0.55);
      }
      .pill-live {
        display: inline-flex;
        align-items: center;
        background: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
        border-radius: 999px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
      }

      /* Animated Step Ribbon */
      .stepper-wrap {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 10px;
        margin-bottom: 1.15rem;
      }
      @media (max-width: 900px) {
        .stepper-wrap { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      }
      .step-chip {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 0.7rem 0.9rem;
        display: flex;
        align-items: center;
        gap: 10px;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
      }
      .step-chip:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px -12px rgba(15, 23, 42, 0.16);
      }
      .step-chip-done {
        border-color: #A7F3D0;
        background: linear-gradient(180deg, #FFFFFF 0%, #F0FDF9 100%);
      }
      .step-chip-pending {
        border-color: #FDE68A;
        background: linear-gradient(180deg, #FFFFFF 0%, #FFFBEB 100%);
      }
      .step-num {
        width: 26px;
        height: 26px;
        border-radius: 50%;
        font-size: 12px;
        font-weight: 800;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
      }
      .step-num-done { background: #00D09C; color: #FFFFFF; }
      .step-num-pending { background: #F59E0B; color: #FFFFFF; }

      /* KPI Cards */
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.1rem 1.2rem;
        min-height: 122px;
        box-shadow: 0 6px 20px -12px rgba(15, 23, 42, 0.08);
        transition: transform 0.22s ease, box-shadow 0.22s ease;
      }
      .kpi-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 14px 28px -14px rgba(15, 23, 42, 0.14);
      }
      .kpi-label {
        font-size: 12px;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.04em;
      }
      .kpi-value {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 24px;
        font-weight: 800;
        color: #0F172A;
        margin-top: 6px;
        line-height: 1.2;
      }
      .kpi-sub {
        font-size: 12.5px;
        color: #64748B;
        margin-top: 6px;
      }

      /* White Content Panels */
      .biz-panel {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 18px;
        padding: 1.25rem 1.35rem;
        box-shadow: 0 8px 24px -14px rgba(15, 23, 42, 0.08);
        margin-bottom: 1rem;
      }
      .panel-kicker {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #00A87E;
      }
      .panel-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 17px;
        font-weight: 800;
        color: #0F172A;
        margin: 2px 0 10px 0;
      }

      /* Customer Review Cards */
      .voice-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #00D09C;
        border-radius: 12px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
        transition: background 0.2s ease, transform 0.2s ease;
      }
      .voice-card:hover {
        background: #FFFFFF;
        transform: translateX(3px);
      }

      /* Support Explainer Bullet Box */
      .help-card {
        background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 1rem 1.15rem;
      }
      .source-chip {
        display: inline-block;
        background: #EEF2FF;
        color: #4338CA;
        border: 1px solid #C7D2FE;
        border-radius: 999px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
        text-decoration: none;
        margin-right: 6px;
        margin-top: 4px;
      }
      .source-chip:hover { background: #E0E7FF; }

      /* Gmail Mockup Card */
      .gmail-box {
        background: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 14px;
        overflow: hidden;
        box-shadow: 0 10px 24px -14px rgba(15, 23, 42, 0.12);
      }
      .gmail-top {
        background: #F1F5F9;
        padding: 0.6rem 1rem;
        border-bottom: 1px solid #E2E8F0;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 12px;
        font-weight: 700;
        color: #334155;
      }

      /* Styled radio role switcher */
      div[data-testid="stRadio"] > div {
        background: #F1F5F9;
        padding: 4px;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
        gap: 4px;
      }
      div[data-testid="stRadio"] label {
        border-radius: 9px !important;
        padding: 4px 12px !important;
        font-weight: 600 !important;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session State & Pipeline Bootstrap
# ---------------------------------------------------------------------------
if "pipeline_data" not in st.session_state:
    st.session_state.pipeline_data = None
if "mcp_proposal" not in st.session_state:
    st.session_state.mcp_proposal = None
if "mcp_execution" not in st.session_state:
    st.session_state.mcp_execution = None
if "uploaded_csv_name" not in st.session_state:
    st.session_state.uploaded_csv_name = "groww_reviews_sample.csv (Built-in 10-Week Sample)"

try:
    default_secret = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    default_secret = os.getenv("GROQ_API_KEY", "")

if "groq_api_key" not in st.session_state:
    st.session_state.groq_api_key = default_secret

if st.session_state.pipeline_data is None:
    initial_res = run_intelligence_pipeline(
        csv_text=None,
        mf_only=True,
        groq_api_key=st.session_state.groq_api_key or None,
    )
    st.session_state.pipeline_data = initial_res
    st.session_state.mcp_proposal = prepare_mcp_proposals(initial_res)

# ---------------------------------------------------------------------------
# Top Executive Header + Role Toggle (Business Workspace vs Developer & RAG Lab)
# ---------------------------------------------------------------------------
h_left, h_mid, h_right = st.columns([2.05, 1.35, 0.9], vertical_alignment="center")
with h_left:
    st.markdown(
        """
        <div style="display:flex;align-items:center;gap:14px;">
          <div class="groww-logo-box">G</div>
          <div>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              <span class="brand-title" style="font-size:1.38rem;font-weight:800;color:#0F172A;">
                Groww Product &amp; Support Pulse
              </span>
              <span class="pill-live"><span class="live-dot"></span>Live Insights Ready</span>
            </div>
            <div style="font-size:0.86rem;color:#475569;margin-top:2px;">
              Turning raw Mutual Fund app reviews into weekly product priorities &amp; verified customer answers
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with h_mid:
    view_mode = st.radio(
        "Workspace Mode",
        options=["👔 Business Workspace", "🛠️ Developer & RAG Lab"],
        horizontal=True,
        label_visibility="collapsed",
    )

with h_right:
    with st.popover("📂 Data CSV", use_container_width=True):
        st.markdown("**Analyze Custom Reviews CSV**")
        pop_file = st.file_uploader("Upload CSV", type=["csv"], key="top_csv_upload")
        pop_mf_only = st.toggle("Mutual Fund reviews only", value=True, key="top_mf_toggle")
        if st.button("Analyze Reviews", type="primary", use_container_width=True, key="top_run_btn"):
            csv_txt = pop_file.getvalue().decode("utf-8", errors="replace") if pop_file else None
            st.session_state.uploaded_csv_name = pop_file.name if pop_file else "groww_reviews_sample.csv"
            with st.spinner("Analyzing customer reviews & verifying official Groww docs..."):
                res = run_intelligence_pipeline(
                    csv_text=csv_txt,
                    mf_only=pop_mf_only,
                    groq_api_key=st.session_state.groq_api_key.strip() or None,
                )
                st.session_state.pipeline_data = res
                st.session_state.mcp_proposal = prepare_mcp_proposals(res)
                st.session_state.mcp_execution = None
            st.rerun()
        st.download_button(
            "Download Sample CSV",
            data=DEFAULT_REVIEWS_CSV.read_bytes(),
            file_name="groww_reviews_sample.csv",
            mime="text/csv",
            use_container_width=True,
        )

p = st.session_state.pipeline_data
mcp = st.session_state.mcp_proposal
fee = p["step1_intelligence"]["fee_detection"]
pulse = p["step2_weekly_pulse"]
explainer = p["step3_fee_explainer"]
themes = p["step1_intelligence"]["themes"]
top_theme = themes[0] if themes else {"theme_name": "N/A", "share_pct": 0}
is_approved = st.session_state.mcp_execution is not None

st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

# ===========================================================================
# VIEW 1: BUSINESS WORKSPACE (Default, Clean, Animated, Executive-Ready)
# ===========================================================================
if view_mode == "👔 Business Workspace":
    # 1. Animated 4-Stage Progress Ribbon
    step4_cls = "step-chip step-chip-done" if is_approved else "step-chip step-chip-pending"
    step4_num_cls = "step-num step-num-done" if is_approved else "step-num step-num-pending"
    step4_label = "Saved & Draft Ready" if is_approved else "Awaiting Your Approval"

    st.markdown(
        f"""
        <div class="stepper-wrap anim-card">
          <div class="step-chip step-chip-done">
            <span class="step-num step-num-done">&#10003;</span>
            <div>
              <div style="font-size:12.5px;font-weight:700;color:#0F172A;">1. Reviews Collected</div>
              <div style="font-size:11px;color:#64748B;">{p['meta']['analyzed_reviews_count']} MF reviews ({p['meta']['date_range']['start']} &rarr; {p['meta']['date_range']['end']})</div>
            </div>
          </div>
          <div class="step-chip step-chip-done">
            <span class="step-num step-num-done">&#10003;</span>
            <div>
              <div style="font-size:12.5px;font-weight:700;color:#0F172A;">2. Themes &amp; Fee Signal</div>
              <div style="font-size:11px;color:#64748B;">{len(themes)} themes • Exit Load confusion flagged</div>
            </div>
          </div>
          <div class="step-chip step-chip-done">
            <span class="step-num step-num-done">&#10003;</span>
            <div>
              <div style="font-size:12.5px;font-weight:700;color:#0F172A;">3. Brief &amp; Help Macro</div>
              <div style="font-size:11px;color:#64748B;">{pulse['word_count']}-word Pulse &bull; {len(explainer['bullets'])} verified bullets</div>
            </div>
          </div>
          <div class="{step4_cls}">
            <span class="{step4_num_cls}">{"&#10003;" if is_approved else "4"}</span>
            <div>
              <div style="font-size:12.5px;font-weight:700;color:#0F172A;">4. Team Sign-Off</div>
              <div style="font-size:11px;color:#64748B;">{step4_label}</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. Executive KPI Cards
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown(
            f"""<div class="kpi-card anim-card anim-delay-1">
              <div class="kpi-label">Reviews Analyzed</div>
              <div class="kpi-value">{p['meta']['analyzed_reviews_count']}</div>
              <div class="kpi-sub">Last 10 weeks • App &amp; Play Store</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""<div class="kpi-card anim-card anim-delay-2">
              <div class="kpi-label">Top Issue Volume</div>
              <div class="kpi-value" style="color:#00A87E;">{top_theme['share_pct']}%</div>
              <div class="kpi-sub">{top_theme['theme_name']}</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            f"""<div class="kpi-card anim-card anim-delay-3" style="border-color:#FDE68A;">
              <div class="kpi-label" style="color:#B45309;">Recurring Fee Confusion</div>
              <div class="kpi-value" style="color:#0F172A;">Exit Load</div>
              <div class="kpi-sub">{fee['mention_count']} reviews &bull; {fee['thumbs_up_impact']} helpful votes</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k4:
        badge_txt = "Approved" if is_approved else "Needs Review"
        badge_col = "#00A87E" if is_approved else "#D97706"
        badge_sub = "Notes saved & Gmail draft ready" if is_approved else "Review & approve below"
        st.markdown(
            f"""<div class="kpi-card anim-card anim-delay-4">
              <div class="kpi-label">Action Status</div>
              <div class="kpi-value" style="color:{badge_col};">{badge_txt}</div>
              <div class="kpi-sub">{badge_sub}</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

    # 3. Visual Insights Row: Interactive Theme Chart + Real Customer Voices
    col_chart, col_quotes = st.columns([1.15, 1], gap="large")

    with col_chart:
        st.markdown(
            """<div class="biz-panel anim-card">
              <div class="panel-kicker">Customer Sentiment Breakdown</div>
              <div class="panel-title">Top Customer Themes by Review Volume</div>
            """,
            unsafe_allow_html=True,
        )
        chart_df = pd.DataFrame(
            [
                {
                    "Theme": t["theme_name"],
                    "Reviews": t["review_count"],
                    "Share %": t["share_pct"],
                    "Avg Rating": t["avg_rating"],
                    "Priority": "Top 3 Priority" if i < 3 else "Other Theme",
                }
                for i, t in enumerate(themes)
            ]
        )
        bar_chart = (
            alt.Chart(chart_df)
            .mark_bar(cornerRadiusTopRight=8, cornerRadiusBottomRight=8, height=28)
            .encode(
                x=alt.X("Reviews:Q", title="Number of Reviews"),
                y=alt.Y("Theme:N", sort="-x", title=None, axis=alt.Axis(labelLimit=210, labelFontSize=12)),
                color=alt.Color(
                    "Priority:N",
                    scale=alt.Scale(domain=["Top 3 Priority", "Other Theme"], range=["#00D09C", "#CBD5E1"]),
                    legend=alt.Legend(orient="top", title=None),
                ),
                tooltip=["Theme", "Reviews", "Share %", "Avg Rating"],
            )
            .properties(height=230)
            .configure_view(strokeWidth=0)
            .configure_axis(gridColor="#F1F5F9", domainColor="#E2E8F0", labelColor="#334155")
        )
        st.altair_chart(bar_chart, use_container_width=True)
        st.info(
            "**Why users are confused:** Many investors see **\"0% Commission\"** on Groww and expect zero deductions on withdrawal—so AMC **Exit Loads**, **SIP FIFO installment aging**, and **fund switches** come as an unwelcome surprise."
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_quotes:
        st.markdown(
            """<div class="biz-panel anim-card">
              <div class="panel-kicker">Voice of Customer</div>
              <div class="panel-title">3 Real User Quotes Driving This Week's Focus</div>
            """,
            unsafe_allow_html=True,
        )
        for q in p["step1_intelligence"]["quotes"]:
            stars = "★" * q["rating"] + "☆" * (5 - q["rating"])
            safe_quote = html.escape(q["quote"])
            st.markdown(
                f"""<div class="voice-card">
                  <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;margin-bottom:5px;">
                    <span style="font-weight:700;color:#0F172A;">{html.escape(q['theme_name'])}</span>
                    <span style="color:#F59E0B;font-weight:700;">{stars} <span style="color:#64748B;font-weight:500;">&bull; 👍 {q['thumbs_up']}</span></span>
                  </div>
                  <div style="font-size:13px;color:#1E293B;line-height:1.45;">"{safe_quote}"</div>
                  <div style="font-size:11px;color:#64748B;margin-top:5px;">{html.escape(q['source'])} &bull; {html.escape(q['review_date'])}</div>
                </div>""",
                unsafe_allow_html=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

    # 4. Executive Brief & Customer Support Help Card
    col_brief, col_support = st.columns(2, gap="large")

    with col_brief:
        st.markdown(
            f"""<div class="biz-panel anim-card">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                <div>
                  <div class="panel-kicker">Internal Product Update</div>
                  <div class="panel-title" style="margin-bottom:4px;">Weekly Product Pulse</div>
                </div>
                <span style="background:#ECFDF5;color:#047857;border:1px solid #A7F3D0;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;">
                  {pulse['word_count']} / 250 words &#10003;
                </span>
              </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(pulse["markdown"])
        st.download_button(
            "⬇️ Download Weekly Pulse (.md)",
            data=pulse["markdown"].encode("utf-8"),
            file_name="weekly_product_pulse.md",
            mime="text/markdown",
            use_container_width=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with col_support:
        st.markdown(
            f"""<div class="biz-panel anim-card">
              <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                <div>
                  <div class="panel-kicker">Ready-to-Use Support Macro</div>
                  <div class="panel-title" style="margin-bottom:4px;">{html.escape(explainer['title'])}</div>
                </div>
                <span style="background:#EEF2FF;color:#4338CA;border:1px solid #C7D2FE;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;">
                  Last checked: {explainer['last_checked']}
                </span>
              </div>
              <div class="help-card">
            """,
            unsafe_allow_html=True,
        )
        for b in explainer["bullets"]:
            st.markdown(f"- {b}")

        links_html = "".join(
            f'<a class="source-chip" href="{html.escape(l["url"])}" target="_blank">{html.escape(l["title"])} &#8599;</a>'
            for l in explainer["source_links"]
        )
        st.markdown(
            f"""
              <div style="margin-top:10px;padding-top:8px;border-top:1px solid #E2E8F0;">
                <div style="font-size:11.5px;font-weight:700;color:#64748B;margin-bottom:4px;">VERIFIED GROWW OFFICIAL SOURCES</div>
                {links_html}
              </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 5. Business-Friendly Approval & Send-to-Tools Section
    st.markdown(
        """<div class="biz-panel anim-card" style="border-color:#C7D2FE;">
          <div class="panel-kicker" style="color:#4F46E5;">Human Approval Required</div>
          <div class="panel-title">Review &amp; Approve Team Actions</div>
          <p style="font-size:13px;color:#475569;margin-top:-4px;margin-bottom:12px;">
            Nothing is saved to your team documents or Gmail Drafts until you review and approve below. Emails are <strong>never sent automatically</strong>.
          </p>
        """,
        unsafe_allow_html=True,
    )

    a1, a2 = st.columns([1, 1.35], gap="large")
    with a1:
        biz_approve_notes = st.checkbox("Save entry to **Product Notes (Google Docs / Log)**", value=True, key="biz_notes_chk")
        biz_approve_email = st.checkbox("Create **Gmail Draft** for Support & Product Leads", value=True, key="biz_email_chk")
        biz_approver = st.text_input("Approved By", value="Product & Support Lead", key="biz_approver")

        st.markdown(
            f"""<div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;padding:0.9rem;font-size:12.5px;color:#334155;margin-top:8px;">
              <strong>What gets logged to Product Notes:</strong>
              <ul style="margin:6px 0 0 16px;padding:0;">
                <li>Date: <strong>{p['meta']['generated_date']}</strong></li>
                <li>Top 3 Themes &amp; 249-word Weekly Pulse</li>
                <li>Flagged Fee Issue: <strong>Exit Load Misunderstanding</strong></li>
                <li>{len(explainer['bullets'])} verified explainer bullets + 2 Groww links</li>
              </ul>
            </div>""",
            unsafe_allow_html=True,
        )

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        if st.button("✅ Approve & Save Notes + Email Draft", type="primary", use_container_width=True, key="biz_approve_btn"):
            exec_res = execute_approved_mcp(
                proposal_id=mcp["proposal_id"],
                approve_notes=biz_approve_notes,
                approve_email=biz_approve_email,
                edited_subject=st.session_state.get("biz_subj"),
                edited_body=st.session_state.get("biz_body"),
                reviewer_name=biz_approver,
            )
            st.session_state.mcp_execution = exec_res
            st.rerun()

    with a2:
        email_args = mcp["actions"]["create_email_draft"]["arguments"]
        st.markdown(
            """<div class="gmail-box">
              <div class="gmail-top">
                <span>✉️ Gmail Draft Preview</span>
                <span style="background:#ECFDF5;color:#047857;border:1px solid #A7F3D0;padding:2px 8px;border-radius:999px;font-size:11px;">
                  Draft Only &bull; No Auto-Send
                </span>
              </div>
            </div>""",
            unsafe_allow_html=True,
        )
        st.text_input("Subject", value=email_args["subject"], key="biz_subj")
        st.text_area("Email Body (Editable)", value=email_args["body"], height=230, key="biz_body")

    if is_approved:
        persisted = get_persisted_state()
        st.success("✅ **Approved & Saved!** Entry appended to Product Notes and Email Draft created (not sent).")
        out_c1, out_c2 = st.columns(2)
        with out_c1:
            if persisted["notes_md"]:
                st.download_button(
                    "📄 Download Saved Notes Entry (.md)",
                    data=persisted["notes_md"].encode("utf-8"),
                    file_name="notes_doc.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
        with out_c2:
            if persisted["email_draft"]:
                st.download_button(
                    "✉️ Download Saved Email Draft (.json)",
                    data=json.dumps(persisted["email_draft"], indent=2).encode("utf-8"),
                    file_name="email_draft.json",
                    mime="application/json",
                    use_container_width=True,
                )
    st.markdown("</div>", unsafe_allow_html=True)

# ===========================================================================
# VIEW 2: DEVELOPER & RAG LAB (Technical Inspection, MCP Payloads & n8n)
# ===========================================================================
else:
    st.markdown(
        """
        <div class="biz-panel">
          <div class="panel-kicker" style="color:#4F46E5;">Engineering &amp; QA Mode</div>
          <div class="panel-title">Developer, RAG &amp; MCP Inspector</div>
          <p style="font-size:13px;color:#475569;margin:0;">
            Inspect clustering diagnostics, TF-IDF cosine similarity RAG chunks, optional Groq LLM synthesis, raw MCP JSON-RPC tool schemas, webhook dispatch, and n8n Cloud workflow export.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    dev_t1, dev_t2, dev_t3, dev_t4 = st.tabs(
        [
            "🔍 RAG & Context Engineering",
            "🛡️ MCP Schemas & Raw Payloads",
            "📊 Clustering & Fee Signals",
            "🔗 n8n Workflow & Audit Log",
        ]
    )

    with dev_t1:
        d1, d2 = st.columns([1, 1.3])
        with d1:
            st.subheader("LLM & RAG Configuration")
            new_groq = st.text_input(
                "Optional GROQ_API_KEY",
                value=st.session_state.groq_api_key,
                type="password",
                placeholder="gsk_...",
            )
            if st.button("Re-run Pipeline with Current Key", type="primary"):
                st.session_state.groq_api_key = new_groq.strip()
                res = run_intelligence_pipeline(
                    csv_text=None,
                    mf_only=True,
                    groq_api_key=st.session_state.groq_api_key or None,
                )
                st.session_state.pipeline_data = res
                st.session_state.mcp_proposal = prepare_mcp_proposals(res)
                st.session_state.mcp_execution = None
                st.rerun()
            st.caption(f"Pulse Generator: `{pulse['generator']}`")
            st.caption(f"Explainer Generator: `{explainer['generator']}`")
            st.caption(f"Active Dataset: `{st.session_state.uploaded_csv_name}`")

        with d2:
            st.subheader("Retrieved Official Doc Chunks (TF-IDF Cosine Similarity)")
            rag_df = pd.DataFrame(p["rag_context"]["retrieved_chunks"])
            if not rag_df.empty:
                st.dataframe(
                    rag_df[["chunk_id", "score", "topic", "url", "text"]],
                    use_container_width=True,
                    hide_index=True,
                )

    with dev_t2:
        st.subheader(f"Staged MCP Proposal: `{mcp['proposal_id']}` (`{mcp['status']}`)")
        webhook_input = st.text_input(
            "Optional External Webhook (n8n / Zapier / Make)",
            placeholder="https://mohinisolanki.app.n8n.cloud/webhook/...",
        )
        m1, m2 = st.columns(2)
        with m1:
            st.markdown("**Tool 1 Payload (`append_to_notes_doc`)**")
            st.json(mcp["actions"]["append_to_notes_doc"]["arguments"])
        with m2:
            st.markdown("**Tool 2 Payload (`create_email_draft`, `auto_send: false`)**")
            st.json(mcp["actions"]["create_email_draft"]["arguments"])

        if st.button("Execute Approved MCP Tools (Dev Trigger)", type="primary"):
            exec_res = execute_approved_mcp(
                proposal_id=mcp["proposal_id"],
                approve_notes=True,
                approve_email=True,
                reviewer_name="Developer QA",
                webhook_url=webhook_input.strip() or None,
            )
            st.session_state.mcp_execution = exec_res
            st.success("Executed both MCP tools and updated outputs/ + mcp_audit_log.json")

        with st.expander("MCP Tool Input Schemas"):
            st.json(MCP_TOOL_SCHEMAS)

    with dev_t3:
        st.subheader("Fee Keyword Detection Signals")
        st.json(fee["all_fee_signals"])
        st.subheader("Tagged Reviews Sample (with K-Means Cluster ID & Theme ID)")
        df_dev = pd.DataFrame(p["step1_intelligence"]["reviews_preview"])
        if not df_dev.empty:
            st.dataframe(df_dev, use_container_width=True, hide_index=True)

    with dev_t4:
        st.subheader("n8n Cloud Workflow Integration")
        st.markdown(
            "- Target n8n Workflow: `https://mohinisolanki.app.n8n.cloud/workflow/BbLq9tPcqpAKsuKD`\n"
            "- Import `n8n/Groww_Review_Workflow_Complete.json` via `... → Import from File...` in n8n."
        )
        n8n_path = Path(__file__).resolve().parent / "n8n" / "Groww_Review_Workflow_Complete.json"
        if n8n_path.exists():
            st.download_button(
                "Download Groww_Review_Workflow_Complete.json",
                data=n8n_path.read_bytes(),
                file_name="Groww_Review_Workflow_Complete.json",
                mime="application/json",
            )
        st.subheader("Persisted MCP Audit Trail")
        persisted = get_persisted_state()
        if persisted["audit_log"]:
            st.dataframe(pd.DataFrame(persisted["audit_log"][::-1]), use_container_width=True, hide_index=True)
        else:
            st.info("No MCP executions recorded yet.")
