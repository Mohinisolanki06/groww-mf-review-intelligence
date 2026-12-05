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
    page_title="Groww Pulse — Customer Review Intelligence",
    page_icon="🟢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Modern SaaS CSS & Motion Animations
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');

      html, body, [class*="css"] {
        font-family: 'Inter', system-ui, -apple-system, sans-serif;
        color: #0F172A;
      }
      h1, h2, h3, .brand-title {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
      }

      /* Hide Streamlit chrome cleanly */
      header[data-testid="stHeader"],
      [data-testid="stToolbar"],
      [data-testid="stDecoration"],
      [data-testid="stStatusWidget"],
      #MainMenu,
      footer {
        display: none !important;
        height: 0 !important;
      }

      .stApp {
        background:
          radial-gradient(circle at 12% 4%, rgba(0, 208, 156, 0.11) 0%, transparent 42%),
          radial-gradient(circle at 88% 12%, rgba(83, 103, 255, 0.09) 0%, transparent 40%),
          #F6F8FB;
      }
      .block-container {
        padding-top: 1.75rem;
        padding-bottom: 3rem;
        max-width: 1180px;
      }

      /* Motion Keyframes */
      @keyframes fadeSlideUp {
        0% { opacity: 0; transform: translateY(18px); }
        100% { opacity: 1; transform: translateY(0); }
      }
      @keyframes floatGentle {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-7px); }
      }
      @keyframes livePulse {
        0% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0.55); }
        70% { box-shadow: 0 0 0 8px rgba(0, 208, 156, 0); }
        100% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0); }
      }
      @keyframes shimmerLine {
        0% { background-position: -200% 0; }
        100% { background-position: 200% 0; }
      }

      .anim-up { animation: fadeSlideUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) both; }
      .delay-1 { animation-delay: 0.06s; }
      .delay-2 { animation-delay: 0.14s; }
      .delay-3 { animation-delay: 0.22s; }
      .delay-4 { animation-delay: 0.30s; }

      .float-card {
        animation: fadeSlideUp 0.7s cubic-bezier(0.16, 1, 0.3, 1) both,
                   floatGentle 5.5s ease-in-out 0.8s infinite;
      }

      .live-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #00D09C;
        animation: livePulse 2s infinite;
        margin-right: 7px;
      }

      /* Brand & Pills */
      .logo-mark {
        width: 40px;
        height: 40px;
        flex-shrink: 0;
        border-radius: 12px;
        background: linear-gradient(135deg, #00D09C 0%, #5367FF 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 18px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 8px 18px -6px rgba(0, 208, 156, 0.5);
      }
      .hero-pill {
        display: inline-flex;
        align-items: center;
        background: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
        border-radius: 999px;
        padding: 5px 14px;
        font-size: 12.5px;
        font-weight: 700;
        margin-bottom: 14px;
      }
      .hero-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: clamp(1.95rem, 3.2vw, 2.75rem);
        font-weight: 800;
        line-height: 1.15;
        letter-spacing: -0.025em;
        color: #0F172A;
        margin: 0 0 14px 0;
      }
      .hero-gradient-text {
        background: linear-gradient(90deg, #00A87E 0%, #5367FF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
      }
      .hero-sub {
        font-size: 1.04rem;
        line-height: 1.6;
        color: #475569;
        margin: 0 0 22px 0;
      }

      /* Floating Hero Preview Mockup */
      .preview-shell {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 22px;
        padding: 1.35rem;
        box-shadow: 0 24px 50px -18px rgba(15, 23, 42, 0.16);
      }
      .shimmer-bar {
        height: 5px;
        border-radius: 99px;
        background: linear-gradient(90deg, #00D09C 0%, #5367FF 50%, #00D09C 100%);
        background-size: 200% 100%;
        animation: shimmerLine 3.2s linear infinite;
        margin-bottom: 14px;
      }
      .mini-row {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.6rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
      }

      /* How It Works Cards */
      .step-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 18px;
        padding: 1.35rem;
        height: 100%;
        box-shadow: 0 8px 24px -16px rgba(15, 23, 42, 0.08);
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
      }
      .step-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 18px 36px -16px rgba(0, 208, 156, 0.22);
        border-color: #A7F3D0;
      }
      .step-num-badge {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 34px;
        height: 34px;
        border-radius: 10px;
        background: linear-gradient(135deg, #ECFDF5 0%, #EEF2FF 100%);
        color: #047857;
        font-weight: 800;
        font-size: 13px;
        margin-bottom: 10px;
      }

      /* Workspace Cards */
      .data-strip {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 14px;
        padding: 0.8rem 1.15rem;
        margin: 0.65rem 0 0.85rem 0;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
      }
      .insight-banner {
        background: linear-gradient(90deg, #FFFFFF 0%, #F0FDF9 100%);
        border: 1px solid #A7F3D0;
        border-left: 5px solid #00D09C;
        border-radius: 14px;
        padding: 0.95rem 1.25rem;
        margin: 0.5rem 0 1rem 0;
        font-size: 14.5px;
        color: #0F172A;
      }
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1rem 1.2rem;
        min-height: 108px;
        box-shadow: 0 6px 20px -14px rgba(15, 23, 42, 0.08);
      }
      .kpi-label {
        font-size: 11.5px;
        font-weight: 700;
        color: #64748B;
        text-transform: uppercase;
        letter-spacing: 0.05em;
      }
      .kpi-value {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 22px;
        font-weight: 800;
        color: #0F172A;
        margin-top: 6px;
      }
      .kpi-sub { font-size: 12px; color: #64748B; margin-top: 4px; }

      .biz-panel {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.2rem 1.3rem;
        box-shadow: 0 8px 24px -16px rgba(15, 23, 42, 0.08);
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
      .voice-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #00D09C;
        border-radius: 12px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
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
      button[data-baseweb="tab"] {
        font-weight: 700 !important;
        font-size: 14px !important;
        padding: 10px 18px !important;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Per-User Session State Initialization (Multi-User Isolated)
# ---------------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = "home"
if "show_uploader" not in st.session_state:
    st.session_state.show_uploader = False
if "dev_mode" not in st.session_state:
    st.session_state.dev_mode = False
if "pipeline_data" not in st.session_state:
    st.session_state.pipeline_data = None
if "mcp_proposal" not in st.session_state:
    st.session_state.mcp_proposal = None
if "mcp_execution" not in st.session_state:
    st.session_state.mcp_execution = None
if "session_notes_entry" not in st.session_state:
    st.session_state.session_notes_entry = None
if "session_email_draft" not in st.session_state:
    st.session_state.session_email_draft = None
if "dataset_label" not in st.session_state:
    st.session_state.dataset_label = "groww_reviews_sample.csv (10-Week Demo)"
if "is_custom_csv" not in st.session_state:
    st.session_state.is_custom_csv = False

try:
    default_secret = st.secrets.get("GROQ_API_KEY", "")
except Exception:
    default_secret = os.getenv("GROQ_API_KEY", "")

if "groq_api_key" not in st.session_state:
    st.session_state.groq_api_key = default_secret


def _ensure_pipeline_loaded() -> None:
    if st.session_state.pipeline_data is None:
        res = run_intelligence_pipeline(
            csv_text=None,
            mf_only=True,
            groq_api_key=st.session_state.groq_api_key or None,
        )
        st.session_state.pipeline_data = res
        st.session_state.mcp_proposal = prepare_mcp_proposals(res)


def _short_fee_label(fee_det: dict) -> str:
    if not fee_det.get("identified"):
        return "None Detected"
    mapping = {
        "exit_load": "Exit Load",
        "expense_ratio": "Expense Ratio",
        "stamp_duty": "Stamp Duty",
        "platform_commission": "0% Commission Confusion",
        "taxes_dp": "Tax / DP Charges",
    }
    return mapping.get(fee_det.get("fee_key", ""), "Fee Confusion")


# ===========================================================================
# PAGE 1: ANIMATED SAAS HOMEPAGE
# ===========================================================================
if st.session_state.page == "home":
    # Top Navbar
    nav_l, nav_r = st.columns([3.5, 1.1], vertical_alignment="center")
    with nav_l:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:12px;">
              <div class="logo-mark">G</div>
              <div>
                <span class="brand-title" style="font-size:1.2rem;font-weight:800;color:#0F172A;">Groww Pulse</span>
                <span style="font-size:12px;color:#64748B;margin-left:8px;">Product &amp; Support Intelligence</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with nav_r:
        if st.button("Let's Try  →", type="primary", use_container_width=True, key="nav_try_btn"):
            _ensure_pipeline_loaded()
            st.session_state.page = "workspace"
            st.session_state.show_uploader = False
            st.rerun()

    st.markdown("<div style='height:18px;'></div>", unsafe_allow_html=True)

    # Hero Section
    hero_l, hero_r = st.columns([1.15, 0.95], gap="large", vertical_alignment="center")
    with hero_l:
        st.markdown(
            """
            <div class="anim-up">
              <div class="hero-pill"><span class="live-dot"></span>Built for Product &amp; Support Teams</div>
              <h1 class="hero-title">
                Turn Customer Reviews into <span class="hero-gradient-text">Clear Updates &amp; Support Answers</span>
              </h1>
              <p class="hero-sub">
                Stop sifting through hundreds of app reviews by hand. Upload any review CSV to uncover top friction themes, catch recurring fee misunderstandings, and draft verified customer replies—with your approval before anything is saved.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta1, cta2 = st.columns(2, gap="small")
        with cta1:
            if st.button("🚀 Let's Try Live Demo", type="primary", use_container_width=True, key="hero_demo_btn"):
                _ensure_pipeline_loaded()
                st.session_state.page = "workspace"
                st.session_state.show_uploader = False
                st.rerun()
        with cta2:
            if st.button("📤 Upload Your Reviews CSV", use_container_width=True, key="hero_upload_btn"):
                _ensure_pipeline_loaded()
                st.session_state.page = "workspace"
                st.session_state.show_uploader = True
                st.rerun()

        st.markdown(
            "<div style='margin-top:10px;font-size:12.5px;color:#64748B;'>No login required &bull; Works with Play Store, App Store, or Support CSVs &bull; Private per-session workspace</div>",
            unsafe_allow_html=True,
        )

    with hero_r:
        st.markdown(
            """
            <div class="preview-shell float-card">
              <div class="shimmer-bar"></div>
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
                <span style="font-size:12px;font-weight:800;color:#0F172A;">WEEKLY SNAPSHOT PREVIEW</span>
                <span style="background:#ECFDF5;color:#047857;border:1px solid #A7F3D0;border-radius:999px;padding:2px 10px;font-size:11px;font-weight:700;">Ready in Seconds</span>
              </div>
              <div class="mini-row">
                <div>
                  <div style="font-size:11px;font-weight:700;color:#64748B;">TOP THEME DETECTED</div>
                  <div style="font-size:13.5px;font-weight:700;color:#0F172A;">Fee &amp; Exit Load Transparency</div>
                </div>
                <span style="font-size:14px;font-weight:800;color:#00A87E;">50% share</span>
              </div>
              <div class="mini-row">
                <div>
                  <div style="font-size:11px;font-weight:700;color:#64748B;">WEEKLY PRODUCT PULSE</div>
                  <div style="font-size:13.5px;font-weight:700;color:#0F172A;">Top 3 themes + 3 quotes + 3 actions</div>
                </div>
                <span style="font-size:12px;font-weight:700;color:#047857;">&le;250 words</span>
              </div>
              <div class="mini-row" style="margin-bottom:0;">
                <div>
                  <div style="font-size:11px;font-weight:700;color:#64748B;">SAFE HUMAN SIGN-OFF</div>
                  <div style="font-size:13.5px;font-weight:700;color:#0F172A;">Notes Entry + Gmail Draft</div>
                </div>
                <span style="background:#EEF2FF;color:#4338CA;padding:3px 9px;border-radius:999px;font-size:11px;font-weight:700;">No Auto-Send</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:34px;'></div>", unsafe_allow_html=True)

    # How It Works Section
    st.markdown(
        """
        <div class="anim-up delay-1" style="text-align:center;margin-bottom:18px;">
          <div style="font-size:12px;font-weight:800;letter-spacing:0.08em;color:#00A87E;text-transform:uppercase;">How It Helps Your Team</div>
          <h2 style="font-size:1.65rem;font-weight:800;color:#0F172A;margin:4px 0;">From Raw Feedback to Approved Action in 3 Steps</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2, s3 = st.columns(3, gap="medium")
    with s1:
        st.markdown(
            """
            <div class="step-card anim-up delay-2">
              <div class="step-num-badge">01</div>
              <h3 style="font-size:16px;font-weight:800;margin:0 0 6px 0;color:#0F172A;">Upload Any Reviews CSV</h3>
              <p style="font-size:13.5px;color:#475569;line-height:1.55;margin:0;">
                Drop your Play Store, App Store, or customer feedback CSV—or click <strong>Let's Try Live Demo</strong> to test instantly with 10 weeks of Groww reviews.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            """
            <div class="step-card anim-up delay-3">
              <div class="step-num-badge">02</div>
              <h3 style="font-size:16px;font-weight:800;margin:0 0 6px 0;color:#0F172A;">Spot Themes &amp; Fee Confusion</h3>
              <p style="font-size:13.5px;color:#475569;line-height:1.55;margin:0;">
                Automatically clusters top pain points, pulls 3 real customer quotes, and highlights the #1 misunderstood fee or billing charge.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            """
            <div class="step-card anim-up delay-4">
              <div class="step-num-badge">03</div>
              <h3 style="font-size:16px;font-weight:800;margin:0 0 6px 0;color:#0F172A;">Approve Brief &amp; Support Draft</h3>
              <p style="font-size:13.5px;color:#475569;line-height:1.55;margin:0;">
                Creates a crisp &le;250-word Product Pulse and a source-backed Support macro. You review and approve before saving Notes or an Email Draft.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)

    # Who Uses It
    w1, w2 = st.columns(2, gap="medium")
    with w1:
        st.markdown(
            """
            <div class="biz-panel anim-up delay-3">
              <div class="panel-kicker">For Product Managers</div>
              <div class="panel-title">Weekly Customer Pulse Without Manual Tagging</div>
              <p style="font-size:13.5px;color:#475569;line-height:1.55;margin:0;">
                Get ranked issue themes, verbatim user voices, and 3 concrete product improvement ideas ready to share in weekly leadership reviews.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with w2:
        st.markdown(
            """
            <div class="biz-panel anim-up delay-4">
              <div class="panel-kicker" style="color:#4F46E5;">For Support Leads</div>
              <div class="panel-title">Facts-Only Replies Linked to Official Policies</div>
              <p style="font-size:13.5px;color:#475569;line-height:1.55;margin:0;">
                Turn recurring billing confusion into clear, neutral 6-bullet explanations with verified help links—staged safely as a draft, never auto-sent.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ===========================================================================
# PAGE 2: INTERACTIVE PRODUCT WORKSPACE
# ===========================================================================
else:
    _ensure_pipeline_loaded()

    # Top Workspace Header
    wh_l, wh_r = st.columns([3.7, 1.0], vertical_alignment="center")
    with wh_l:
        st.markdown(
            """
            <div style="display:flex;align-items:center;gap:12px;">
              <div class="logo-mark">G</div>
              <div>
                <div class="brand-title" style="font-size:1.25rem;font-weight:800;color:#0F172A;">
                  Groww Pulse Workspace
                </div>
                <div style="font-size:0.84rem;color:#64748B;">
                  Upload reviews, inspect customer themes, and approve your team brief &amp; support draft
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with wh_r:
        if st.button("← Back to Home", use_container_width=True, key="back_home_btn"):
            st.session_state.page = "home"
            st.session_state.dev_mode = False
            st.rerun()

    # Prominent Upload & Data Source Section
    p = st.session_state.pipeline_data
    mcp = st.session_state.mcp_proposal
    fee = p["step1_intelligence"]["fee_detection"]
    pulse = p["step2_weekly_pulse"]
    explainer = p["step3_fee_explainer"]
    themes = p["step1_intelligence"]["themes"]
    top_theme = themes[0] if themes else {"theme_name": "N/A", "share_pct": 0}
    is_approved = st.session_state.mcp_execution is not None

    dataset_badge = (
        f"Uploaded File: {html.escape(st.session_state.dataset_label)}"
        if st.session_state.is_custom_csv
        else f"Demo Dataset: {html.escape(st.session_state.dataset_label)}"
    )
    st.markdown(
        f"""
        <div class="data-strip anim-up">
          <div>
            <span style="font-size:12px;font-weight:700;color:#047857;background:#ECFDF5;border:1px solid #A7F3D0;padding:3px 10px;border-radius:999px;margin-right:8px;">Active Data</span>
            <strong style="font-size:13.5px;color:#0F172A;">{dataset_badge}</strong>
            <span style="font-size:12.5px;color:#64748B;margin-left:8px;">({p['meta']['analyzed_reviews_count']} reviews &bull; {p['meta']['date_range']['start']} to {p['meta']['date_range']['end']})</span>
          </div>
          <div style="font-size:12px;color:#64748B;">Want to analyze your own file? Open the uploader below &darr;</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("📤 Upload Your Own Reviews CSV (or Download Sample Template)", expanded=st.session_state.show_uploader):
        u1, u2 = st.columns([1.4, 1], gap="medium")
        with u1:
            uploaded_csv = st.file_uploader(
                "Drop any customer reviews CSV file here",
                type=["csv"],
                key="ws_csv_uploader",
            )
            mf_filter = st.toggle(
                "Focus on Mutual Fund reviews (automatically uses all rows if none match)",
                value=True,
                key="ws_mf_toggle",
            )
        with u2:
            st.markdown(
                "**CSV Format Guide**\n"
                "- **Required column:** `review_text` *(or `review`, `comment`, `feedback`, `content`)*\n"
                "- **Optional columns:** `review_date`, `star_rating`, `thumbs_up`, `source`"
            )
            st.download_button(
                "⬇️ Download Sample CSV Template",
                data=DEFAULT_REVIEWS_CSV.read_bytes(),
                file_name="groww_reviews_sample.csv",
                mime="text/csv",
                use_container_width=True,
            )

        b_run, b_reset = st.columns([1, 1])
        with b_run:
            if st.button("🚀 Analyze Uploaded CSV", type="primary", use_container_width=True, key="ws_analyze_btn"):
                if uploaded_csv is None:
                    st.warning("Please choose a `.csv` file above first, or use the pre-loaded Demo Dataset.")
                else:
                    try:
                        raw_txt = uploaded_csv.getvalue().decode("utf-8", errors="replace")
                        with st.spinner("Analyzing your reviews..."):
                            new_res = run_intelligence_pipeline(
                                csv_text=raw_txt,
                                mf_only=mf_filter,
                                groq_api_key=st.session_state.groq_api_key.strip() or None,
                            )
                            st.session_state.pipeline_data = new_res
                            st.session_state.mcp_proposal = prepare_mcp_proposals(new_res)
                            st.session_state.mcp_execution = None
                            st.session_state.session_notes_entry = None
                            st.session_state.session_email_draft = None
                            st.session_state.dataset_label = uploaded_csv.name
                            st.session_state.is_custom_csv = True
                            st.session_state.show_uploader = False
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
        with b_reset:
            if st.button("🔄 Reset to 10-Week Groww Demo", use_container_width=True, key="ws_reset_btn"):
                demo_res = run_intelligence_pipeline(
                    csv_text=None,
                    mf_only=True,
                    groq_api_key=st.session_state.groq_api_key.strip() or None,
                )
                st.session_state.pipeline_data = demo_res
                st.session_state.mcp_proposal = prepare_mcp_proposals(demo_res)
                st.session_state.mcp_execution = None
                st.session_state.session_notes_entry = None
                st.session_state.session_email_draft = None
                st.session_state.dataset_label = "groww_reviews_sample.csv (10-Week Demo)"
                st.session_state.is_custom_csv = False
                st.session_state.show_uploader = False
                st.rerun()

    # Dynamic Key Finding & Summary Cards
    if not st.session_state.dev_mode:
        fee_short = _short_fee_label(fee)
        if fee.get("identified"):
            finding_text = (
                f"<strong>{top_theme['share_pct']}% of reviews</strong> fall under "
                f"<strong>{html.escape(top_theme['theme_name'])}</strong>, with "
                f"<strong>{html.escape(fee['identified_fee_issue'])}</strong> flagged in {fee['mention_count']} reviews."
            )
        else:
            finding_text = (
                f"<strong>{top_theme['share_pct']}% of reviews</strong> fall under "
                f"<strong>{html.escape(top_theme['theme_name'])}</strong>. No recurring fee misunderstanding was detected in this file."
            )

        st.markdown(
            f'<div class="insight-banner anim-up"><strong>Key Finding:</strong> {finding_text}</div>',
            unsafe_allow_html=True,
        )

        k1, k2, k3 = st.columns(3, gap="medium")
        with k1:
            st.markdown(
                f"""<div class="kpi-card">
                  <div class="kpi-label">Reviews Analyzed</div>
                  <div class="kpi-value">{p['meta']['analyzed_reviews_count']}</div>
                  <div class="kpi-sub">Total rows read: {p['meta']['total_input_reviews']}</div>
                </div>""",
                unsafe_allow_html=True,
            )
        with k2:
            st.markdown(
                f"""<div class="kpi-card" style="border-color:#FDE68A;">
                  <div class="kpi-label" style="color:#B45309;">Top Fee Confusion</div>
                  <div class="kpi-value">{html.escape(fee_short)}</div>
                  <div class="kpi-sub">{fee['mention_count']} mentions &bull; {fee.get('thumbs_up_impact', 0)} helpful votes</div>
                </div>""",
                unsafe_allow_html=True,
            )
        with k3:
            st_word = "Approved & Saved" if is_approved else "Ready to Approve"
            st_col = "#00A87E" if is_approved else "#D97706"
            st_sub = "Notes & Email Draft ready in Tab 2" if is_approved else "Review & sign off in Tab 2"
            st.markdown(
                f"""<div class="kpi-card">
                  <div class="kpi-label">Approval Status</div>
                  <div class="kpi-value" style="color:{st_col};">{st_word}</div>
                  <div class="kpi-sub">{st_sub}</div>
                </div>""",
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        tab_insights, tab_approve = st.tabs(
            [
                "📊 1. Customer Insights",
                "📝 2. Review Outputs & Approve",
            ]
        )

        with tab_insights:
            c_chart, c_quotes = st.columns([1.1, 1], gap="large")
            with c_chart:
                st.markdown(
                    """<div class="biz-panel">
                      <div class="panel-kicker">Where Friction Happens</div>
                      <div class="panel-title">Top Themes by Review Volume</div>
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
                            "Priority": "Top 3 Focus" if i < 3 else "Other",
                        }
                        for i, t in enumerate(themes)
                    ]
                )
                chart = (
                    alt.Chart(chart_df)
                    .mark_bar(cornerRadiusTopRight=8, cornerRadiusBottomRight=8, height=28)
                    .encode(
                        x=alt.X("Reviews:Q", title="Number of Reviews"),
                        y=alt.Y("Theme:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, labelFontSize=12)),
                        color=alt.Color(
                            "Priority:N",
                            scale=alt.Scale(domain=["Top 3 Focus", "Other"], range=["#00D09C", "#CBD5E1"]),
                            legend=alt.Legend(orient="top", title=None),
                        ),
                        tooltip=["Theme", "Reviews", "Share %", "Avg Rating"],
                    )
                    .properties(height=230)
                    .configure_view(strokeWidth=0)
                    .configure_axis(gridColor="#F1F5F9", domainColor="#E2E8F0", labelColor="#334155")
                )
                st.altair_chart(chart, use_container_width=True)
                st.markdown("</div>", unsafe_allow_html=True)

            with c_quotes:
                st.markdown(
                    """<div class="biz-panel">
                      <div class="panel-kicker">Voice of Customer</div>
                      <div class="panel-title">3 Real User Quotes</div>
                    """,
                    unsafe_allow_html=True,
                )
                for q in p["step1_intelligence"]["quotes"]:
                    stars = "★" * q["rating"] + "☆" * (5 - q["rating"])
                    st.markdown(
                        f"""<div class="voice-card">
                          <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px;">
                            <span style="font-weight:700;color:#0F172A;">{html.escape(q['theme_name'])}</span>
                            <span style="color:#F59E0B;font-weight:700;">{stars} <span style="color:#64748B;font-weight:500;">&bull; 👍 {q['thumbs_up']}</span></span>
                          </div>
                          <div style="font-size:13px;color:#1E293B;line-height:1.45;">"{html.escape(q['quote'])}"</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )
                st.markdown("</div>", unsafe_allow_html=True)

        with tab_approve:
            col_outputs, col_signoff = st.columns([1.35, 1], gap="large")
            with col_outputs:
                st.markdown(
                    f"""<div class="biz-panel" style="margin-bottom:14px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                        <div>
                          <div class="panel-kicker">Internal Brief</div>
                          <div class="panel-title">Weekly Product Pulse</div>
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

                st.markdown(
                    f"""<div class="biz-panel">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                        <div>
                          <div class="panel-kicker" style="color:#4F46E5;">Customer Support Answer</div>
                          <div class="panel-title">{html.escape(explainer['title'])}</div>
                        </div>
                        <span style="background:#EEF2FF;color:#4338CA;border:1px solid #C7D2FE;border-radius:999px;padding:3px 10px;font-size:11.5px;font-weight:700;">
                          Last checked: {explainer['last_checked']}
                        </span>
                      </div>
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
                    <div style="margin-top:10px;padding-top:10px;border-top:1px solid #E2E8F0;">
                      <div style="font-size:11px;font-weight:700;color:#64748B;margin-bottom:4px;">VERIFIED OFFICIAL SOURCES</div>
                      {links_html}
                    </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with col_signoff:
                email_args = mcp["actions"]["create_email_draft"]["arguments"]
                st.markdown(
                    f"""<div class="biz-panel" style="border-color:#C7D2FE;">
                      <div class="panel-kicker" style="color:#4F46E5;">Human Sign-Off</div>
                      <div class="panel-title">Approve &amp; Save Drafts</div>
                      <p style="font-size:13px;color:#475569;margin-top:-4px;">
                        Nothing is saved until you approve. Email drafts <strong>never auto-send</strong>.
                      </p>
                      <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:10px;padding:0.75rem;font-size:12.5px;color:#334155;margin-bottom:10px;">
                        <div><strong>Email Subject:</strong> {html.escape(email_args['subject'])}</div>
                      </div>
                    """,
                    unsafe_allow_html=True,
                )

                biz_notes = st.checkbox("Save entry to Product Notes", value=True, key="biz_notes_chk")
                biz_email = st.checkbox("Create Email Draft (No Auto-Send)", value=True, key="biz_email_chk")
                biz_approver = st.text_input("Approved By", value="Product & Support Lead", key="biz_approver")

                with st.expander("✏️ Optional: Edit email text before saving"):
                    edited_subj = st.text_input("Subject", value=email_args["subject"], key="biz_subj")
                    edited_body = st.text_area("Body", value=email_args["body"], height=200, key="biz_body")

                if st.button("✅ Approve & Save Notes + Email Draft", type="primary", use_container_width=True, key="biz_approve_btn"):
                    exec_res = execute_approved_mcp(
                        proposal_id=mcp["proposal_id"],
                        approve_notes=biz_notes,
                        approve_email=biz_email,
                        edited_subject=edited_subj,
                        edited_body=edited_body,
                        reviewer_name=biz_approver,
                    )
                    st.session_state.mcp_execution = exec_res
                    notes_tool = exec_res["executed_tools"].get("append_to_notes_doc", {})
                    email_tool = exec_res["executed_tools"].get("create_email_draft", {})
                    st.session_state.session_notes_entry = notes_tool.get("appended_entry")
                    st.session_state.session_email_draft = email_tool.get("draft")
                    st.rerun()

                if is_approved:
                    st.success("✅ Approved! Your Notes entry and Email Draft are ready below.")
                    if st.session_state.session_notes_entry:
                        entry = st.session_state.session_notes_entry
                        notes_md_text = (
                            f"# Product Notes — {entry['date']}\n\n"
                            f"- **Top Themes:** {', '.join(entry['top_themes'])}\n"
                            f"- **Fee Issue:** {entry['identified_fee_issue']}\n\n"
                            f"{entry['weekly_pulse']}\n"
                        )
                        st.download_button(
                            "📄 Download Your Notes Entry (.md)",
                            data=notes_md_text.encode("utf-8"),
                            file_name="notes_doc.md",
                            mime="text/markdown",
                            use_container_width=True,
                        )
                    if st.session_state.session_email_draft:
                        st.download_button(
                            "✉️ Download Your Email Draft (.json)",
                            data=json.dumps(st.session_state.session_email_draft, indent=2).encode("utf-8"),
                            file_name="email_draft.json",
                            mime="application/json",
                            use_container_width=True,
                        )
                st.markdown("</div>", unsafe_allow_html=True)

    # =======================================================================
    # TECHNICAL / EVALUATOR MODE (Toggled via quiet footer switch)
    # =======================================================================
    else:
        st.info("🔧 **Engineering & Assignment Inspector Active** — Toggle off in the footer below to return to the customer-facing view.")
        dev_t1, dev_t2, dev_t3, dev_t4 = st.tabs(
            [
                "🔍 RAG & Context Engineering",
                "🛡️ MCP Schemas & Payloads",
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

            with d2:
                st.subheader("Retrieved Official Doc Chunks (TF-IDF Cosine Similarity)")
                rag_df = pd.DataFrame(p["rag_context"]["retrieved_chunks"])
                if not rag_df.empty:
                    st.dataframe(rag_df[["chunk_id", "score", "topic", "url", "text"]], use_container_width=True, hide_index=True)

        with dev_t2:
            st.subheader(f"Staged MCP Proposal: `{mcp['proposal_id']}` (`{mcp['status']}`)")
            webhook_input = st.text_input("Optional External Webhook (n8n / Zapier / Make)", placeholder="https://mohinisolanki.app.n8n.cloud/webhook/...")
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
                st.success("Executed both MCP tools.")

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
            st.subheader("MCP Audit Trail")
            persisted = get_persisted_state()
            if persisted["audit_log"]:
                st.dataframe(pd.DataFrame(persisted["audit_log"][::-1]), use_container_width=True, hide_index=True)

    # Quiet Footer Switch for Evaluators
    st.divider()
    f_l, f_r = st.columns([3.2, 1.3])
    with f_l:
        st.caption("Groww Pulse • Private per-session workspace • Drafts never auto-send without your approval")
    with f_r:
        dev_toggle = st.toggle("🔧 Engineering Inspector", value=st.session_state.dev_mode, key="footer_dev_toggle")
        if dev_toggle != st.session_state.dev_mode:
            st.session_state.dev_mode = dev_toggle
            st.rerun()
