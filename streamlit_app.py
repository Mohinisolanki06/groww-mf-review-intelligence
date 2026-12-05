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
# Minimal, Calm Groww Fintech CSS + Smooth Animations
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

      /* Hide default Streamlit chrome */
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
        background: radial-gradient(circle at 10% 0%, rgba(0,208,156,0.07) 0%, transparent 40%),
                    #F5F7FA;
      }
      .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1180px;
      }

      @keyframes fadeSlideUp {
        0% { opacity: 0; transform: translateY(10px); }
        100% { opacity: 1; transform: translateY(0); }
      }
      @keyframes livePulse {
        0% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0.5); }
        70% { box-shadow: 0 0 0 7px rgba(0, 208, 156, 0); }
        100% { box-shadow: 0 0 0 0 rgba(0, 208, 156, 0); }
      }

      .anim-card {
        animation: fadeSlideUp 0.45s cubic-bezier(0.16, 1, 0.3, 1) both;
      }
      .live-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #00D09C;
        animation: livePulse 2.2s infinite;
        margin-right: 6px;
      }
      .groww-logo-box {
        width: 42px;
        height: 42px;
        flex-shrink: 0;
        border-radius: 12px;
        background: linear-gradient(135deg, #00D09C 0%, #5367FF 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 19px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 8px 18px -6px rgba(0, 208, 156, 0.5);
      }
      .pill-live {
        display: inline-flex;
        align-items: center;
        background: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
        border-radius: 999px;
        padding: 3px 11px;
        font-size: 12px;
        font-weight: 600;
      }

      /* 1-Line Insight Callout */
      .insight-banner {
        background: linear-gradient(90deg, #FFFFFF 0%, #F0FDF9 100%);
        border: 1px solid #A7F3D0;
        border-left: 5px solid #00D09C;
        border-radius: 14px;
        padding: 0.95rem 1.25rem;
        margin: 0.75rem 0 1rem 0;
        font-size: 14.5px;
        color: #0F172A;
        box-shadow: 0 6px 18px -12px rgba(15, 23, 42, 0.1);
      }

      /* 3 Spacious KPI Cards */
      .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.05rem 1.25rem;
        min-height: 110px;
        box-shadow: 0 6px 20px -14px rgba(15, 23, 42, 0.08);
        transition: transform 0.2s ease, box-shadow 0.2s ease;
      }
      .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 24px -14px rgba(15, 23, 42, 0.14);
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
        font-size: 24px;
        font-weight: 800;
        color: #0F172A;
        margin-top: 6px;
      }
      .kpi-sub {
        font-size: 12.5px;
        color: #64748B;
        margin-top: 4px;
      }

      /* White Content Panels */
      .biz-panel {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 16px;
        padding: 1.25rem 1.35rem;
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
        margin: 2px 0 12px 0;
      }

      .voice-card {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #00D09C;
        border-radius: 12px;
        padding: 0.9rem 1rem;
        margin-bottom: 0.7rem;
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

      /* Clean Tab Styling */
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
# Session State & Pipeline Bootstrap
# ---------------------------------------------------------------------------
if "pipeline_data" not in st.session_state:
    st.session_state.pipeline_data = None
if "mcp_proposal" not in st.session_state:
    st.session_state.mcp_proposal = None
if "mcp_execution" not in st.session_state:
    st.session_state.mcp_execution = None
if "uploaded_csv_name" not in st.session_state:
    st.session_state.uploaded_csv_name = "groww_reviews_sample.csv"
if "dev_mode" not in st.session_state:
    st.session_state.dev_mode = False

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

p = st.session_state.pipeline_data
mcp = st.session_state.mcp_proposal
fee = p["step1_intelligence"]["fee_detection"]
pulse = p["step2_weekly_pulse"]
explainer = p["step3_fee_explainer"]
themes = p["step1_intelligence"]["themes"]
top_theme = themes[0] if themes else {"theme_name": "N/A", "share_pct": 0}
is_approved = st.session_state.mcp_execution is not None

# ---------------------------------------------------------------------------
# Minimal Top Header
# ---------------------------------------------------------------------------
h_left, h_right = st.columns([3.8, 0.9], vertical_alignment="center")
with h_left:
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:14px;">
          <div class="groww-logo-box">G</div>
          <div>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              <span class="brand-title" style="font-size:1.35rem;font-weight:800;color:#0F172A;">
                Groww Product &amp; Support Pulse
              </span>
              <span class="pill-live"><span class="live-dot"></span>{p['meta']['analyzed_reviews_count']} MF Reviews &bull; {p['meta']['date_range']['start']} to {p['meta']['date_range']['end']}</span>
            </div>
            <div style="font-size:0.86rem;color:#64748B;margin-top:2px;">
              Weekly customer insights &amp; verified fee guidance for Product and Support teams
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with h_right:
    with st.popover("⚙️ Options", use_container_width=True):
        st.markdown("**Upload Custom Reviews CSV**")
        pop_file = st.file_uploader("Choose CSV", type=["csv"], key="top_csv_upload")
        pop_mf_only = st.toggle("Mutual Fund reviews only", value=True, key="top_mf_toggle")
        if st.button("Analyze Reviews", type="primary", use_container_width=True, key="top_run_btn"):
            csv_txt = pop_file.getvalue().decode("utf-8", errors="replace") if pop_file else None
            st.session_state.uploaded_csv_name = pop_file.name if pop_file else "groww_reviews_sample.csv"
            with st.spinner("Analyzing reviews..."):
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
        st.divider()
        st.session_state.dev_mode = st.toggle(
            "🛠️ Developer & RAG Lab",
            value=st.session_state.dev_mode,
            help="Switch to technical mode to inspect RAG chunks, MCP schemas, and n8n setup.",
        )

# ===========================================================================
# VIEW 1: CLEAN EXECUTIVE BUSINESS WORKSPACE (Default)
# ===========================================================================
if not st.session_state.dev_mode:
    # 1. Single-sentence Headline Takeaway
    st.markdown(
        f"""
        <div class="insight-banner anim-card">
          <strong>This Week's Key Finding:</strong>
          <strong>{top_theme['share_pct']}% of Mutual Fund complaints</strong> center on <strong>Exit Load surprises</strong>—customers see <em>"0% commission"</em> on Groww and don't expect AMC exit loads on redemptions, SIP installments, or switches.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. 3 Spacious Summary Cards
    k1, k2, k3 = st.columns(3, gap="medium")
    with k1:
        st.markdown(
            f"""<div class="kpi-card anim-card">
              <div class="kpi-label">Customer Reviews</div>
              <div class="kpi-value">{p['meta']['analyzed_reviews_count']}</div>
              <div class="kpi-sub">App &amp; Play Store &bull; Last 10 weeks</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            f"""<div class="kpi-card anim-card" style="border-color:#FDE68A;">
              <div class="kpi-label" style="color:#B45309;">Top Fee Confusion</div>
              <div class="kpi-value">Exit Load</div>
              <div class="kpi-sub">{fee['mention_count']} mentions &bull; {fee['thumbs_up_impact']} helpful votes</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with k3:
        status_word = "Approved & Saved" if is_approved else "Ready to Approve"
        status_color = "#00A87E" if is_approved else "#D97706"
        status_sub = "Notes updated & Gmail draft created" if is_approved else "Review & confirm in Tab 3"
        st.markdown(
            f"""<div class="kpi-card anim-card">
              <div class="kpi-label">Action Status</div>
              <div class="kpi-value" style="color:{status_color};">{status_word}</div>
              <div class="kpi-sub">{status_sub}</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # 3. Clean 3-Tab Progressive Flow (No Repetition, No Wall of Text)
    tab_insights, tab_outputs, tab_approve = st.tabs(
        [
            "📊 1. Customer Insights",
            "📝 2. Team Brief & Help Answer",
            "✅ 3. Approve & Save",
        ]
    )

    with tab_insights:
        c_chart, c_quotes = st.columns([1.1, 1], gap="large")
        with c_chart:
            st.markdown(
                """<div class="biz-panel">
                  <div class="panel-kicker">Where Friction Happens</div>
                  <div class="panel-title">Top Themes in Recent Reviews</div>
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
                        "Group": "Top 3 Focus" if i < 3 else "Other",
                    }
                    for i, t in enumerate(themes)
                ]
            )
            chart = (
                alt.Chart(chart_df)
                .mark_bar(cornerRadiusTopRight=8, cornerRadiusBottomRight=8, height=28)
                .encode(
                    x=alt.X("Reviews:Q", title="Reviews"),
                    y=alt.Y("Theme:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220, labelFontSize=12)),
                    color=alt.Color(
                        "Group:N",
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

    with tab_outputs:
        col_b, col_s = st.columns(2, gap="large")
        with col_b:
            st.markdown(
                f"""<div class="biz-panel">
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <div>
                      <div class="panel-kicker">For Product Team</div>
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
                "⬇️ Download Pulse (.md)",
                data=pulse["markdown"].encode("utf-8"),
                file_name="weekly_product_pulse.md",
                mime="text/markdown",
                use_container_width=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

        with col_s:
            st.markdown(
                f"""<div class="biz-panel">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
                    <div>
                      <div class="panel-kicker">For Customer Support</div>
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
                <div style="margin-top:12px;padding-top:10px;border-top:1px solid #E2E8F0;">
                  <div style="font-size:11px;font-weight:700;color:#64748B;margin-bottom:4px;">OFFICIAL GROWW SOURCES</div>
                  {links_html}
                </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab_approve:
        email_args = mcp["actions"]["create_email_draft"]["arguments"]
        st.markdown(
            f"""<div class="biz-panel">
              <div class="panel-kicker" style="color:#4F46E5;">Final Sign-Off</div>
              <div class="panel-title">Save to Team Notes &amp; Create Gmail Draft</div>
              <p style="font-size:13.5px;color:#475569;margin-top:-4px;">
                Review what will be saved below. Your email is saved strictly as a <strong>Draft (never auto-sent)</strong>.
              </p>
              <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:12px;padding:1rem;font-size:13px;color:#1E293B;margin-bottom:14px;">
                <div><strong>1. Product Notes Entry:</strong> Logs {p['meta']['generated_date']} summary, top 3 themes, 249-word pulse, and Exit Load explainer.</div>
                <div style="margin-top:6px;"><strong>2. Gmail Draft Subject:</strong> <code>{html.escape(email_args['subject'])}</code></div>
              </div>
            """,
            unsafe_allow_html=True,
        )

        c_left, c_right = st.columns(2)
        with c_left:
            biz_notes = st.checkbox("Save to Product Notes", value=True, key="biz_notes_chk")
            biz_email = st.checkbox("Create Gmail Draft (No Auto-Send)", value=True, key="biz_email_chk")
        with c_right:
            biz_approver = st.text_input("Approved By", value="Product & Support Lead", key="biz_approver")

        with st.expander("✏️ Optional: Edit email text before saving"):
            edited_subj = st.text_input("Subject", value=email_args["subject"], key="biz_subj")
            edited_body = st.text_area("Body", value=email_args["body"], height=220, key="biz_body")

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
            st.rerun()

        if is_approved:
            persisted = get_persisted_state()
            st.success("✅ Saved! Entry added to Product Notes and Email Draft created (auto-send disabled).")
            d1, d2 = st.columns(2)
            with d1:
                if persisted["notes_md"]:
                    st.download_button(
                        "📄 Download Notes Entry (.md)",
                        data=persisted["notes_md"].encode("utf-8"),
                        file_name="notes_doc.md",
                        mime="text/markdown",
                        use_container_width=True,
                    )
            with d2:
                if persisted["email_draft"]:
                    st.download_button(
                        "✉️ Download Email Draft (.json)",
                        data=json.dumps(persisted["email_draft"], indent=2).encode("utf-8"),
                        file_name="email_draft.json",
                        mime="application/json",
                        use_container_width=True,
                    )
        st.markdown("</div>", unsafe_allow_html=True)

# ===========================================================================
# VIEW 2: DEVELOPER & RAG LAB (Accessed via ⚙️ Options -> Developer & RAG Lab)
# ===========================================================================
else:
    st.info("🛠️ **Developer & RAG Lab Mode Active** — Toggle off in **⚙️ Options** (top-right) to return to the clean Business View.")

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
