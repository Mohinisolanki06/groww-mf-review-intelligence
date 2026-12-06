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
    page_icon=":material/insights:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Monochrome Lucide-Style SVG Icons (16px / 18px)
# ---------------------------------------------------------------------------
SVG_ICONS = {
    "logo": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>',
    "upload": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/></svg>',
    "sparkles": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',
    "shield": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/></svg>',
    "file": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/></svg>',
    "thumbs": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg>',
    "ext": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 7h10v10"/><path d="M7 17 17 7"/></svg>',
    "info": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
    "check": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    "minus": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" x2="19" y1="12" y2="12"/></svg>',
    "users": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "layers": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
}

# ---------------------------------------------------------------------------
# Minimalist Fintech CSS (Groww / Stripe / Linear Design System)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');

      html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #111827;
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
        background: #FAFAFB;
      }
      .block-container {
        padding-top: 2rem;
        padding-bottom: 3.5rem;
        max-width: 1140px;
      }

      /* Subtle editorial entrance */
      @keyframes fadeIn {
        0% { opacity: 0; transform: translateY(8px); }
        100% { opacity: 1; transform: translateY(0); }
      }
      .fade-in { animation: fadeIn 0.4s cubic-bezier(0.16, 1, 0.3, 1) both; }
      .d1 { animation-delay: 0.05s; }
      .d2 { animation-delay: 0.10s; }
      .d3 { animation-delay: 0.15s; }

      /* Brand Mark */
      .logo-mark {
        width: 38px;
        height: 38px;
        flex-shrink: 0;
        border-radius: 10px;
        background: #00B386;
        color: #FFFFFF;
        display: inline-flex;
        align-items: center;
        justify-content: center;
      }
      .eyebrow {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #ECFDF5;
        color: #065F46;
        border: 1px solid #D1FAE5;
        border-radius: 999px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
        margin-bottom: 14px;
      }
      .hero-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: clamp(1.95rem, 3.1vw, 2.65rem);
        font-weight: 800;
        line-height: 1.14;
        letter-spacing: -0.025em;
        color: #111827;
        margin: 0 0 14px 0;
      }
      .hero-sub {
        font-size: 1.02rem;
        line-height: 1.62;
        color: #4B5563;
        margin: 0 0 22px 0;
      }

      /* Clean Mockup Card */
      .preview-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 1.35rem;
        box-shadow: 0 10px 25px -15px rgba(17, 24, 39, 0.12);
      }
      .preview-row {
        background: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 10px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.6rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
      }

      /* Step Cards */
      .step-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 1.35rem;
        height: 100%;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
        transition: border-color 0.2s ease, transform 0.2s ease;
      }
      .step-card:hover {
        border-color: #CBD5E1;
        transform: translateY(-2px);
      }
      .icon-box {
        width: 36px;
        height: 36px;
        border-radius: 9px;
        background: #F3F4F6;
        color: #111827;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 12px;
      }

      /* Marketing Sections */
      .hero-grid-bg {
        background-image: radial-gradient(#E5E7EB 1px, transparent 1px);
        background-size: 22px 22px;
        border-radius: 20px;
        padding: 1.5rem 1.75rem;
        border: 1px solid #ECEEF2;
        background-color: #FFFFFF;
      }
      @keyframes growBar {
        0% { width: 0%; }
      }
      .bar-track {
        width: 100%;
        height: 7px;
        background: #F3F4F6;
        border-radius: 99px;
        overflow: hidden;
        margin-top: 6px;
      }
      .bar-fill-green {
        height: 100%;
        background: #00B386;
        border-radius: 99px;
        animation: growBar 0.9s cubic-bezier(0.16, 1, 0.3, 1) both;
      }
      .bar-fill-slate {
        height: 100%;
        background: #9CA3AF;
        border-radius: 99px;
        animation: growBar 1.1s cubic-bezier(0.16, 1, 0.3, 1) both;
      }
      .stat-strip {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 1.15rem 1.4rem;
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 16px;
        margin: 24px 0 34px 0;
      }
      @media (max-width: 768px) {
        .stat-strip { grid-template-columns: 1fr; }
      }
      .stat-item { padding-left: 12px; border-left: 1px solid #E5E7EB; }
      .stat-item:first-child { padding-left: 0; border-left: none; }
      .compare-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 1.35rem 1.4rem;
        height: 100%;
      }
      .compare-row {
        display: flex;
        align-items: flex-start;
        gap: 10px;
        font-size: 13.5px;
        color: #374151;
        margin-bottom: 10px;
        line-height: 1.5;
      }
      .cta-dark-band {
        background: #111827;
        color: #FFFFFF;
        border-radius: 16px;
        padding: 2rem 2rem;
        margin-top: 28px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 16px;
      }

      /* Workspace Elements */
      .data-strip {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 0.75rem 1.1rem;
        margin: 0.75rem 0;
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
      }
      .finding-box {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 0.9rem 1.15rem;
        margin: 0.5rem 0 1rem 0;
        font-size: 14px;
        color: #1F2937;
        display: flex;
        align-items: flex-start;
        gap: 10px;
      }
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        min-height: 102px;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
      }
      .kpi-label {
        font-size: 11.5px;
        font-weight: 600;
        color: #6B7280;
        text-transform: uppercase;
        letter-spacing: 0.04em;
      }
      .kpi-value {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 22px;
        font-weight: 700;
        color: #111827;
        margin-top: 6px;
      }
      .kpi-sub { font-size: 12px; color: #6B7280; margin-top: 4px; }

      .panel {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 1.25rem;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
      }
      .panel-kicker {
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        color: #6B7280;
      }
      .panel-title {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 16.5px;
        font-weight: 700;
        color: #111827;
        margin: 2px 0 12px 0;
      }
      .quote-item {
        background: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
      }
      .source-link {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: #F9FAFB;
        color: #111827;
        border: 1px solid #E5E7EB;
        border-radius: 8px;
        padding: 5px 11px;
        font-size: 12px;
        font-weight: 600;
        text-decoration: none;
        margin-right: 6px;
        margin-top: 4px;
        transition: background 0.15s ease;
      }
      .source-link:hover { background: #F3F4F6; }

      /* Clean Underline Tabs */
      button[data-baseweb="tab"] {
        font-weight: 600 !important;
        font-size: 14px !important;
        padding: 10px 16px !important;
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
if "mcp_rejected" not in st.session_state:
    st.session_state.mcp_rejected = False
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
        "platform_commission": "Commission Confusion",
        "taxes_dp": "Tax / DP Charges",
    }
    return mapping.get(fee_det.get("fee_key", ""), "Fee Confusion")


# ===========================================================================
# PAGE 1: MINIMALIST SAAS HOMEPAGE
# ===========================================================================
if st.session_state.page == "home":
    nav_l, nav_r = st.columns([3.65, 1.35], vertical_alignment="center")
    with nav_l:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:11px;">
              <div class="logo-mark">{SVG_ICONS['logo']}</div>
              <div>
                <span class="brand-title" style="font-size:1.15rem;font-weight:800;color:#111827;">Groww Pulse</span>
                <span style="font-size:12.5px;color:#6B7280;margin-left:8px;">Review Intelligence</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with nav_r:
        if st.button("Open Workspace", icon=":material/arrow_forward:", type="primary", use_container_width=True, key="nav_try_btn"):
            _ensure_pipeline_loaded()
            st.session_state.page = "workspace"
            st.session_state.show_uploader = False
            st.rerun()

    st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)

    # Hero Section
    hero_l, hero_r = st.columns([1.15, 0.95], gap="large", vertical_alignment="center")
    with hero_l:
        st.markdown(
            f"""
            <div class="fade-in">
              <div class="eyebrow">Product &amp; Support Operations</div>
              <h1 class="hero-title">
                Turn Customer Reviews into Clear Updates &amp; Support Answers
              </h1>
              <p class="hero-sub">
                Upload any customer feedback CSV to uncover top friction themes, surface recurring fee misunderstandings, and draft source-backed customer replies—with human sign-off before anything is saved.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta1, cta2, _ = st.columns([1.05, 1.05, 0.5], gap="small")
        with cta1:
            if st.button("Try Live Demo", icon=":material/play_arrow:", type="primary", use_container_width=True, key="hero_demo_btn"):
                _ensure_pipeline_loaded()
                st.session_state.page = "workspace"
                st.session_state.show_uploader = False
                st.rerun()
        with cta2:
            if st.button("Upload CSV", icon=":material/upload_file:", use_container_width=True, key="hero_upload_btn"):
                _ensure_pipeline_loaded()
                st.session_state.page = "workspace"
                st.session_state.show_uploader = True
                st.rerun()

        st.markdown(
            "<div style='margin-top:12px;font-size:12.5px;color:#6B7280;'>No sign-in required &middot; Works with App Store, Play Store, or Support CSVs &middot; Isolated per session</div>",
            unsafe_allow_html=True,
        )

    with hero_r:
        st.markdown(
            """
            <div class="preview-card fade-in d1">
              <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:1px solid #F3F4F6;margin-bottom:12px;">
                <div style="display:flex;align-items:center;gap:6px;white-space:nowrap;">
                  <span style="width:8px;height:8px;border-radius:50%;background:#E5E7EB;display:inline-block;"></span>
                  <span style="width:8px;height:8px;border-radius:50%;background:#E5E7EB;display:inline-block;"></span>
                  <span style="width:8px;height:8px;border-radius:50%;background:#E5E7EB;display:inline-block;"></span>
                  <span style="font-size:11px;font-weight:700;color:#6B7280;margin-left:4px;letter-spacing:0.04em;">WEEKLY PULSE</span>
                </div>
                <span style="background:#ECFDF5;color:#065F46;border:1px solid #D1FAE5;border-radius:999px;padding:2px 10px;font-size:11px;font-weight:600;white-space:nowrap;flex-shrink:0;">226 / 250 words</span>
              </div>

              <div class="preview-row" style="display:block;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span style="font-size:12.5px;font-weight:600;color:#111827;">Fee &amp; Exit Load Transparency</span>
                  <span style="font-size:12.5px;font-weight:700;color:#00B386;">42.9%</span>
                </div>
                <div class="bar-track"><div class="bar-fill-green" style="width:74%;"></div></div>
              </div>

              <div class="preview-row" style="display:block;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span style="font-size:12.5px;font-weight:600;color:#111827;">SIP Autopay &amp; Mandate Failures</span>
                  <span style="font-size:12.5px;font-weight:600;color:#4B5563;">14.3%</span>
                </div>
                <div class="bar-track"><div class="bar-fill-slate" style="width:36%;"></div></div>
              </div>

              <div style="background:#F9FAFB;border:1px solid #E5E7EB;border-radius:10px;padding:0.8rem 0.95rem;margin-top:10px;">
                <div style="font-size:11px;font-weight:700;color:#6B7280;text-transform:uppercase;letter-spacing:0.04em;margin-bottom:4px;">Support Macro Drafted</div>
                <div style="font-size:12.5px;color:#374151;line-height:1.45;">
                  6 neutral facts explaining AMC Exit Load vs. Groww's 0% commission, backed by official Groww Help links.
                </div>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;padding-top:8px;border-top:1px solid #E5E7EB;">
                  <span style="font-size:11.5px;font-weight:600;color:#065F46;">Human Sign-Off Required</span>
                  <span style="background:#FFFFFF;border:1px solid #E5E7EB;color:#374151;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:600;">Draft Only</span>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Outcomes Strip
    st.markdown(
        """
        <div class="stat-strip fade-in d1">
          <div class="stat-item">
            <div style="font-family:'Plus Jakarta Sans',sans-serif;font-size:22px;font-weight:800;color:#111827;">Max 5 Themes</div>
            <div style="font-size:12.5px;color:#6B7280;margin-top:2px;">Automatic clustering with top 3 ranked by customer impact</div>
          </div>
          <div class="stat-item">
            <div style="font-family:'Plus Jakarta Sans',sans-serif;font-size:22px;font-weight:800;color:#00B386;">&le; 250 Words</div>
            <div style="font-size:12.5px;color:#6B7280;margin-top:2px;">Executive-ready weekly brief with verbatim customer quotes</div>
          </div>
          <div class="stat-item">
            <div style="font-family:'Plus Jakarta Sans',sans-serif;font-size:22px;font-weight:800;color:#111827;">Approval-Gated</div>
            <div style="font-size:12.5px;color:#6B7280;margin-top:2px;">Nothing saves to Notes or Email Drafts without your sign-off</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # How It Works
    st.markdown(
        """
        <div class="fade-in d1" style="margin-bottom:14px;">
          <div style="font-size:11.5px;font-weight:700;letter-spacing:0.06em;color:#6B7280;text-transform:uppercase;">Workflow</div>
          <h2 style="font-size:1.45rem;font-weight:800;color:#111827;margin:4px 0 0 0;">How it helps your team in three steps</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    s1, s2, s3 = st.columns(3, gap="medium")
    with s1:
        st.markdown(
            f"""
            <div class="step-card fade-in d1">
              <div class="icon-box">{SVG_ICONS['upload']}</div>
              <h3 style="font-size:15.5px;font-weight:700;margin:0 0 6px 0;color:#111827;">1. Upload Reviews CSV</h3>
              <p style="font-size:13.5px;color:#4B5563;line-height:1.55;margin:0;">
                Drop Play Store, App Store, or customer feedback exports—or start immediately with the built-in 10-week Groww dataset.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            f"""
            <div class="step-card fade-in d2">
              <div class="icon-box">{SVG_ICONS['sparkles']}</div>
              <h3 style="font-size:15.5px;font-weight:700;margin:0 0 6px 0;color:#111827;">2. Surface Fee Confusion</h3>
              <p style="font-size:13.5px;color:#4B5563;line-height:1.55;margin:0;">
                Groups reviews into clear themes, selects 3 verbatim quotes, and pinpoints recurring Exit Load, Expense Ratio, or Stamp Duty confusion.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            f"""
            <div class="step-card fade-in d3">
              <div class="icon-box">{SVG_ICONS['shield']}</div>
              <h3 style="font-size:15.5px;font-weight:700;margin:0 0 6px 0;color:#111827;">3. Approve &amp; Save Drafts</h3>
              <p style="font-size:13.5px;color:#4B5563;line-height:1.55;margin:0;">
                Generates a concise team brief and a source-backed Support macro. You review and approve before saving Notes or an Email Draft.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)

    # Before vs After + Role Fit
    st.markdown(
        """
        <div class="fade-in d1" style="margin-bottom:14px;">
          <div style="font-size:11.5px;font-weight:700;letter-spacing:0.06em;color:#6B7280;text-transform:uppercase;">Why Teams Use Groww Pulse</div>
          <h2 style="font-size:1.45rem;font-weight:800;color:#111827;margin:4px 0 0 0;">Built for Product Managers and Support Leads</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_bef, c_aft = st.columns(2, gap="medium")
    with c_bef:
        st.markdown(
            f"""
            <div class="compare-card fade-in d2">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">
                <span class="icon-box" style="margin-bottom:0;">{SVG_ICONS['layers']}</span>
                <div>
                  <div style="font-size:11px;font-weight:700;color:#6B7280;text-transform:uppercase;">Before</div>
                  <div style="font-size:15.5px;font-weight:700;color:#111827;">Manual Review Triage</div>
                </div>
              </div>
              <div class="compare-row"><span style="color:#9CA3AF;margin-top:2px;">{SVG_ICONS['minus']}</span><span>Hours spent reading raw 1-star and 2-star reviews every week</span></div>
              <div class="compare-row"><span style="color:#9CA3AF;margin-top:2px;">{SVG_ICONS['minus']}</span><span>Fee misunderstandings buried under general app complaints</span></div>
              <div class="compare-row" style="margin-bottom:0;"><span style="color:#9CA3AF;margin-top:2px;">{SVG_ICONS['minus']}</span><span>Inconsistent support explanations across tickets and macros</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_aft:
        st.markdown(
            f"""
            <div class="compare-card fade-in d3" style="border-color:#D1FAE5;">
              <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px;">
                <span class="icon-box" style="margin-bottom:0;background:#ECFDF5;color:#00B386;">{SVG_ICONS['users']}</span>
                <div>
                  <div style="font-size:11px;font-weight:700;color:#065F46;text-transform:uppercase;">With Groww Pulse</div>
                  <div style="font-size:15.5px;font-weight:700;color:#111827;">Product + Support Alignment</div>
                </div>
              </div>
              <div class="compare-row"><span style="color:#00B386;margin-top:2px;">{SVG_ICONS['check']}</span><span>Weekly Product Pulse with top 3 themes, real quotes, and 3 action ideas</span></div>
              <div class="compare-row"><span style="color:#00B386;margin-top:2px;">{SVG_ICONS['check']}</span><span>Neutral 6-bullet Fee Explainer linked to verified Groww help pages</span></div>
              <div class="compare-row" style="margin-bottom:0;"><span style="color:#00B386;margin-top:2px;">{SVG_ICONS['check']}</span><span>Human-approved Notes entry and Gmail Draft (never auto-sent)</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Bottom Dark CTA Banner
    st.markdown(
        """
        <div class="cta-dark-band fade-in d2">
          <div>
            <div style="font-family:'Plus Jakarta Sans',sans-serif;font-size:1.25rem;font-weight:700;color:#FFFFFF;">
              See it in action with real Mutual Fund reviews
            </div>
            <div style="font-size:13.5px;color:#D1D5DB;margin-top:4px;">
              Explore the pre-loaded 10-week Groww demo or upload your own CSV file in seconds.
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    b_l, b_r, _ = st.columns([1.0, 1.0, 1.5], gap="small")
    with b_l:
        if st.button("Launch Live Demo", icon=":material/play_arrow:", type="primary", use_container_width=True, key="bot_demo_btn"):
            _ensure_pipeline_loaded()
            st.session_state.page = "workspace"
            st.session_state.show_uploader = False
            st.rerun()
    with b_r:
        if st.button("Upload Your CSV", icon=":material/upload_file:", use_container_width=True, key="bot_upload_btn"):
            _ensure_pipeline_loaded()
            st.session_state.page = "workspace"
            st.session_state.show_uploader = True
            st.rerun()


# ===========================================================================
# PAGE 2: INTERACTIVE PRODUCT WORKSPACE
# ===========================================================================
else:
    _ensure_pipeline_loaded()

    wh_l, wh_r = st.columns([4.0, 1.0], vertical_alignment="center")
    with wh_l:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:11px;">
              <div class="logo-mark">{SVG_ICONS['logo']}</div>
              <div>
                <div class="brand-title" style="font-size:1.2rem;font-weight:800;color:#111827;">
                  Groww Pulse Workspace
                </div>
                <div style="font-size:0.84rem;color:#6B7280;">
                  Analyze customer reviews, review generated briefs, and approve team outputs
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with wh_r:
        if st.button("Back to Home", icon=":material/arrow_back:", use_container_width=True, key="back_home_btn"):
            st.session_state.page = "home"
            st.session_state.dev_mode = False
            st.rerun()

    p = st.session_state.pipeline_data
    mcp = st.session_state.mcp_proposal
    fee = p["step1_intelligence"]["fee_detection"]
    pulse = p["step2_weekly_pulse"]
    explainer = p["step3_fee_explainer"]
    themes = p["step1_intelligence"]["themes"]
    top_theme = themes[0] if themes else {"theme_name": "N/A", "share_pct": 0}
    is_approved = st.session_state.mcp_execution is not None

    dataset_badge = (
        f"Uploaded: {html.escape(st.session_state.dataset_label)}"
        if st.session_state.is_custom_csv
        else f"Demo: {html.escape(st.session_state.dataset_label)}"
    )
    st.markdown(
        f"""
        <div class="data-strip fade-in">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span style="color:#4B5563;">{SVG_ICONS['file']}</span>
            <strong style="font-size:13px;color:#111827;">{dataset_badge}</strong>
            <span style="font-size:12.5px;color:#6B7280;">&middot; {p['meta']['analyzed_reviews_count']} reviews ({p['meta']['date_range']['start']} to {p['meta']['date_range']['end']})</span>
          </div>
          <span style="font-size:12px;color:#6B7280;">Upload a different CSV below</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Upload Your Own Reviews CSV (or Download Sample Template)", icon=":material/upload_file:", expanded=st.session_state.show_uploader):
        u1, u2 = st.columns([1.4, 1], gap="medium")
        with u1:
            uploaded_csv = st.file_uploader(
                "Select a customer reviews CSV file",
                type=["csv"],
                key="ws_csv_uploader",
            )
            mf_filter = st.toggle(
                "Focus on Mutual Fund reviews (uses all rows if none match)",
                value=True,
                key="ws_mf_toggle",
            )
        with u2:
            st.markdown(
                "**Expected CSV Format**\n"
                "- **Required column:** `review_text` *(or `review`, `comment`, `feedback`, `content`)*\n"
                "- **Optional columns:** `review_date`, `star_rating`, `thumbs_up`, `source`"
            )
            st.download_button(
                "Download Sample CSV",
                data=DEFAULT_REVIEWS_CSV.read_bytes(),
                file_name="groww_reviews_sample.csv",
                mime="text/csv",
                icon=":material/download:",
                use_container_width=True,
            )

        b_run, b_reset = st.columns([1, 1])
        with b_run:
            if st.button("Analyze Uploaded CSV", icon=":material/play_arrow:", type="primary", use_container_width=True, key="ws_analyze_btn"):
                if uploaded_csv is None:
                    st.warning("Select a `.csv` file above first, or continue with the pre-loaded demo dataset.")
                else:
                    try:
                        raw_txt = uploaded_csv.getvalue().decode("utf-8", errors="replace")
                        with st.spinner("Analyzing reviews..."):
                            new_res = run_intelligence_pipeline(
                                csv_text=raw_txt,
                                mf_only=mf_filter,
                                groq_api_key=st.session_state.groq_api_key.strip() or None,
                            )
                            st.session_state.pipeline_data = new_res
                            st.session_state.mcp_proposal = prepare_mcp_proposals(new_res)
                            st.session_state.mcp_execution = None
                            st.session_state.mcp_rejected = False
                            st.session_state.session_notes_entry = None
                            st.session_state.session_email_draft = None
                            st.session_state.dataset_label = uploaded_csv.name
                            st.session_state.is_custom_csv = True
                            st.session_state.show_uploader = False
                        st.rerun()
                    except ValueError as err:
                        st.error(str(err))
        with b_reset:
            if st.button("Reset to Demo Data", icon=":material/refresh:", use_container_width=True, key="ws_reset_btn"):
                demo_res = run_intelligence_pipeline(
                    csv_text=None,
                    mf_only=True,
                    groq_api_key=st.session_state.groq_api_key.strip() or None,
                )
                st.session_state.pipeline_data = demo_res
                st.session_state.mcp_proposal = prepare_mcp_proposals(demo_res)
                st.session_state.mcp_execution = None
                st.session_state.mcp_rejected = False
                st.session_state.session_notes_entry = None
                st.session_state.session_email_draft = None
                st.session_state.dataset_label = "groww_reviews_sample.csv (10-Week Demo)"
                st.session_state.is_custom_csv = False
                st.session_state.show_uploader = False
                st.rerun()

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
            f'<div class="finding-box fade-in"><span style="color:#00B386;margin-top:2px;">{SVG_ICONS["info"]}</span><div><strong>Key Finding:</strong> {finding_text}</div></div>',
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
                f"""<div class="kpi-card">
                  <div class="kpi-label">Primary Fee Confusion</div>
                  <div class="kpi-value">{html.escape(fee_short)}</div>
                  <div class="kpi-sub">{fee['mention_count']} mentions &middot; {fee.get('thumbs_up_impact', 0)} helpful votes</div>
                </div>""",
                unsafe_allow_html=True,
            )
        with k3:
            if is_approved:
                st_word, st_col, st_sub = "Approved", "#00B386", "Notes & Email Draft ready"
            elif st.session_state.mcp_rejected:
                st_word, st_col, st_sub = "Rejected", "#DC2626", "Google Docs & Gmail blocked"
            else:
                st_word, st_col, st_sub = "Pending Gate", "#B45309", "Approve before Docs & Gmail"
            st.markdown(
                f"""<div class="kpi-card">
                  <div class="kpi-label">MCP Approval Gate</div>
                  <div class="kpi-value" style="color:{st_col};">{st_word}</div>
                  <div class="kpi-sub">{st_sub}</div>
                </div>""",
                unsafe_allow_html=True,
            )

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        tab_insights, tab_approve = st.tabs(
            [
                "1. Customer Insights",
                "2. Outputs & Approval",
            ]
        )

        with tab_insights:
            c_chart, c_quotes = st.columns([1.1, 1], gap="large")
            with c_chart:
                st.markdown(
                    """<div class="panel">
                      <div class="panel-kicker">Theme Distribution</div>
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
                    .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, height=26)
                    .encode(
                        x=alt.X("Reviews:Q", title="Reviews"),
                        y=alt.Y("Theme:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, labelFontSize=12)),
                        color=alt.Color(
                            "Priority:N",
                            scale=alt.Scale(domain=["Top 3 Focus", "Other"], range=["#00B386", "#D1D5DB"]),
                            legend=alt.Legend(orient="top", title=None),
                        ),
                        tooltip=["Theme", "Reviews", "Share %", "Avg Rating"],
                    )
                    .properties(height=230)
                    .configure_view(strokeWidth=0)
                    .configure_axis(gridColor="#F3F4F6", domainColor="#E5E7EB", labelColor="#374151")
                )
                st.altair_chart(chart, use_container_width=True)
                top3_pills = "".join(
                    f'<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 10px;border-radius:8px;background:#F9FAFB;border:1px solid #E5E7EB;margin-top:6px;font-size:12.5px;">'
                    f'<span style="font-weight:600;color:#111827;">#{i+1} {html.escape(t["theme_name"])}</span>'
                    f'<span style="color:#065F46;font-weight:600;">{t["review_count"]} reviews ({t["share_pct"]}%)</span></div>'
                    for i, t in enumerate(p["step1_intelligence"]["top_3_themes"])
                )
                st.markdown(
                    f'<div style="margin-top:8px;"><div style="font-size:11px;font-weight:700;color:#6B7280;text-transform:uppercase;letter-spacing:0.04em;">Top 3 Priority Themes</div>{top3_pills}</div></div>',
                    unsafe_allow_html=True,
                )

            with c_quotes:
                st.markdown(
                    """<div class="panel">
                      <div class="panel-kicker">Voice of Customer</div>
                      <div class="panel-title">3 Validated Verbatim Quotes</div>
                    """,
                    unsafe_allow_html=True,
                )
                for q in p["step1_intelligence"]["quotes"]:
                    stars = "★" * q["rating"] + "☆" * (5 - q["rating"])
                    verified_badge = (
                        f'<span style="color:#065F46;background:#ECFDF5;border:1px solid #D1FAE5;border-radius:999px;padding:1px 8px;font-size:10.5px;font-weight:600;display:inline-flex;align-items:center;gap:4px;">{SVG_ICONS["check"]} Verified &middot; {html.escape(q["review_id"])}</span>'
                        if q.get("validated_exact_match", True)
                        else f'<span style="color:#6B7280;font-size:10.5px;">{html.escape(q["review_id"])}</span>'
                    )
                    st.markdown(
                        f"""<div class="quote-item">
                          <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;margin-bottom:5px;gap:6px;flex-wrap:wrap;">
                            <span style="font-weight:600;color:#111827;">{html.escape(q['theme_name'])}</span>
                            <span style="color:#D97706;font-weight:600;display:inline-flex;align-items:center;gap:6px;">
                              {stars}
                              <span style="color:#6B7280;display:inline-flex;align-items:center;gap:3px;">{SVG_ICONS['thumbs']} {q['thumbs_up']}</span>
                            </span>
                          </div>
                          <div style="font-size:13px;color:#374151;line-height:1.48;margin-bottom:6px;">"{html.escape(q['quote'])}"</div>
                          <div>{verified_badge}</div>
                        </div>""",
                        unsafe_allow_html=True,
                    )
                st.markdown("</div>", unsafe_allow_html=True)

        with tab_approve:
            col_outputs, col_signoff = st.columns([1.35, 1], gap="large")
            with col_outputs:
                st.markdown(
                    f"""<div class="panel" style="margin-bottom:14px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                        <div>
                          <div class="panel-kicker">Internal Brief</div>
                          <div class="panel-title">Weekly Product Pulse</div>
                        </div>
                        <span style="background:#ECFDF5;color:#065F46;border:1px solid #D1FAE5;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:600;">
                          {pulse['word_count']} / 250 words
                        </span>
                      </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown(pulse["markdown"])
                st.download_button(
                    "Download Weekly Pulse (.md)",
                    data=pulse["markdown"].encode("utf-8"),
                    file_name="weekly_product_pulse.md",
                    mime="text/markdown",
                    icon=":material/download:",
                    use_container_width=True,
                )
                st.markdown("</div>", unsafe_allow_html=True)

                st.markdown(
                    f"""<div class="panel">
                      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                        <div>
                          <div class="panel-kicker">Support Macro</div>
                          <div class="panel-title">{html.escape(explainer['title'])}</div>
                        </div>
                        <span style="background:#F3F4F6;color:#374151;border:1px solid #E5E7EB;border-radius:999px;padding:3px 10px;font-size:11.5px;font-weight:600;">
                          Last checked: {explainer['last_checked']}
                        </span>
                      </div>
                    """,
                    unsafe_allow_html=True,
                )
                for b in explainer["bullets"]:
                    st.markdown(f"- {b}")

                links_html = "".join(
                    f'<a class="source-link" href="{html.escape(l["url"])}" target="_blank">{html.escape(l["title"])} {SVG_ICONS["ext"]}</a>'
                    for l in explainer["source_links"]
                )
                st.markdown(
                    f"""
                    <div style="margin-top:10px;padding-top:10px;border-top:1px solid #F3F4F6;margin-bottom:10px;">
                      <div style="font-size:11px;font-weight:600;color:#6B7280;margin-bottom:4px;">VERIFIED OFFICIAL SOURCES</div>
                      {links_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                explainer_md = (
                    f"### {explainer['title']}\n\n"
                    + "\n".join(f"- {b}" for b in explainer["bullets"][:6])
                    + "\n\n**Official Sources:**\n"
                    + "\n".join(f"- {l['title']}: {l['url']}" for l in explainer["source_links"][:2])
                    + f"\n\nLast checked: {explainer['last_checked']}\n"
                )
                st.download_button(
                    "Download Fee Explainer (.md)",
                    data=explainer_md.encode("utf-8"),
                    file_name="fee_explainer.md",
                    mime="text/markdown",
                    icon=":material/download:",
                    use_container_width=True,
                )
                st.markdown("</div>", unsafe_allow_html=True)

            with col_signoff:
                notes_args = mcp["actions"]["append_to_notes_doc"]["arguments"]
                email_args = mcp["actions"]["create_email_draft"]["arguments"]
                gate_badge = (
                    '<span style="background:#ECFDF5;color:#065F46;border:1px solid #D1FAE5;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:600;">Approved</span>'
                    if is_approved
                    else (
                        '<span style="background:#FEF2F2;color:#991B1B;border:1px solid #FECACA;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:600;">Rejected</span>'
                        if st.session_state.mcp_rejected
                        else '<span style="background:#FFFBEB;color:#92400E;border:1px solid #FDE68A;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:600;">Pending Gate</span>'
                    )
                )
                st.markdown(
                    f"""<div class="panel">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                        <div>
                          <div class="panel-kicker">MCP Approval Gate</div>
                          <div class="panel-title" style="margin-bottom:4px;">Approve Before Docs &amp; Gmail</div>
                        </div>
                        {gate_badge}
                      </div>
                      <p style="font-size:13px;color:#4B5563;margin-top:2px;">
                        Nothing appends to Google Docs/Notes or creates a Gmail Draft until you approve. Drafts never auto-send.
                      </p>
                      <div style="background:#F9FAFB;border:1px solid #E5E7EB;border-radius:8px;padding:0.75rem;font-size:12.5px;color:#374151;margin-bottom:10px;">
                        <div><strong>Action 1:</strong> Append to Google Docs / Notes ({html.escape(notes_args['date'])})</div>
                        <div style="margin-top:4px;"><strong>Action 2:</strong> Create Gmail Draft — <em>{html.escape(email_args['subject'])}</em></div>
                      </div>
                    """,
                    unsafe_allow_html=True,
                )

                biz_notes = st.checkbox("Append to Google Docs / Product Notes", value=True, key="biz_notes_chk")
                biz_email = st.checkbox("Create Gmail Draft (No Auto-Send)", value=True, key="biz_email_chk")
                biz_approver = st.text_input("Approved By", value="Product & Support Lead", key="biz_approver")

                with st.expander("Preview Google Docs entry & Gmail draft", icon=":material/visibility:"):
                    st.caption("Staged Google Docs / Notes Payload")
                    st.json(notes_args)
                    st.caption("Staged Gmail Draft (auto_send: false)")
                    st.text(f"Subject: {email_args['subject']}\n\n{email_args['body']}")

                with st.expander("Edit email or connect n8n webhook", icon=":material/edit_note:"):
                    edited_subj = st.text_input("Subject", value=email_args["subject"], key="biz_subj")
                    edited_body = st.text_area("Body", value=email_args["body"], height=190, key="biz_body")
                    biz_webhook = st.text_input(
                        "Optional n8n Approval Resume Webhook URL",
                        placeholder="https://mohinisolanki.app.n8n.cloud/webhook/...",
                        key="biz_webhook",
                    )

                gate_b1, gate_b2 = st.columns([1.25, 0.9], gap="small")
                with gate_b1:
                    approve_clicked = st.button(
                        "Approve & Run Actions",
                        icon=":material/check_circle:",
                        type="primary",
                        use_container_width=True,
                        key="biz_approve_btn",
                    )
                with gate_b2:
                    reject_clicked = st.button(
                        "Reject / Hold",
                        icon=":material/cancel:",
                        use_container_width=True,
                        key="biz_reject_btn",
                    )

                if approve_clicked:
                    exec_res = execute_approved_mcp(
                        proposal_id=mcp["proposal_id"],
                        approve_notes=biz_notes,
                        approve_email=biz_email,
                        edited_subject=edited_subj,
                        edited_body=edited_body,
                        reviewer_name=biz_approver,
                        webhook_url=biz_webhook.strip() or None,
                    )
                    st.session_state.mcp_execution = exec_res
                    st.session_state.mcp_rejected = False
                    notes_tool = exec_res["executed_tools"].get("append_to_notes_doc", {})
                    email_tool = exec_res["executed_tools"].get("create_email_draft", {})
                    st.session_state.session_notes_entry = notes_tool.get("appended_entry")
                    st.session_state.session_email_draft = email_tool.get("draft")
                    st.rerun()

                if reject_clicked:
                    execute_approved_mcp(
                        proposal_id=mcp["proposal_id"],
                        approve_notes=False,
                        approve_email=False,
                        reviewer_name=biz_approver,
                    )
                    st.session_state.mcp_execution = None
                    st.session_state.mcp_rejected = True
                    st.session_state.session_notes_entry = None
                    st.session_state.session_email_draft = None
                    st.rerun()

                if is_approved:
                    st.success("Approved. Notes entry appended and Gmail Draft created (auto-send disabled).")
                    if st.session_state.session_notes_entry:
                        entry = st.session_state.session_notes_entry
                        notes_md_text = (
                            f"# Product Notes — {entry['date']}\n\n"
                            f"- **Top Themes:** {', '.join(entry['top_themes'])}\n"
                            f"- **Fee Issue:** {entry['identified_fee_issue']}\n\n"
                            f"{entry['weekly_pulse']}\n"
                        )
                        st.download_button(
                            "Download Notes Entry (.md)",
                            data=notes_md_text.encode("utf-8"),
                            file_name="notes_doc.md",
                            mime="text/markdown",
                            icon=":material/download:",
                            use_container_width=True,
                        )
                    if st.session_state.session_email_draft:
                        st.download_button(
                            "Download Email Draft (.json)",
                            data=json.dumps(st.session_state.session_email_draft, indent=2).encode("utf-8"),
                            file_name="email_draft.json",
                            mime="application/json",
                            icon=":material/download:",
                            use_container_width=True,
                        )
                elif st.session_state.mcp_rejected:
                    st.warning("Rejected — Google Docs / Notes append and Gmail Draft creation were blocked.")
                st.markdown("</div>", unsafe_allow_html=True)

    # =======================================================================
    # TECHNICAL / EVALUATOR MODE (Toggled via quiet footer switch)
    # =======================================================================
    else:
        st.info("Engineering & Assignment Inspector Active — toggle off in the footer below to return to the business view.")
        dev_t1, dev_t2, dev_t3, dev_t4 = st.tabs(
            [
                "RAG & Context Engineering",
                "MCP Schemas & Payloads",
                "Clustering & Fee Signals",
                "n8n Workflow & Audit Log",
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
                if st.button("Re-run Pipeline with Current Key", icon=":material/refresh:", type="primary"):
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

            if st.button("Execute Approved MCP Tools", icon=":material/check_circle:", type="primary"):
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
                "- Import `n8n/Groww_Review_Workflow_Complete.json` via `... -> Import from File...` in n8n."
            )
            n8n_path = Path(__file__).resolve().parent / "n8n" / "Groww_Review_Workflow_Complete.json"
            if n8n_path.exists():
                st.download_button(
                    "Download Groww_Review_Workflow_Complete.json",
                    data=n8n_path.read_bytes(),
                    file_name="Groww_Review_Workflow_Complete.json",
                    mime="application/json",
                    icon=":material/download:",
                )
            st.subheader("MCP Audit Trail")
            persisted = get_persisted_state()
            if persisted["audit_log"]:
                st.dataframe(pd.DataFrame(persisted["audit_log"][::-1]), use_container_width=True, hide_index=True)

    # Quiet Footer Switch for Evaluators
    st.divider()
    f_l, f_r = st.columns([3.2, 1.3])
    with f_l:
        st.caption("Groww Pulse · Private per-session workspace · Email drafts never auto-send without your approval")
    with f_r:
        dev_toggle = st.toggle("Engineering Inspector", value=st.session_state.dev_mode, key="footer_dev_toggle")
        if dev_toggle != st.session_state.dev_mode:
            st.session_state.dev_mode = dev_toggle
            st.rerun()
