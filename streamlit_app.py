from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from backend.engine import DEFAULT_REVIEWS_CSV, run_intelligence_pipeline
from backend.mcp_tools import (
    execute_approved_mcp,
    get_persisted_state,
    prepare_mcp_proposals,
)

st.set_page_config(
    page_title="Groww MF Review Intelligence | RAG + MCP",
    page_icon="🟢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Modern Fintech Styling
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
      html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; }
      .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1320px; }
      .groww-hero {
        background: linear-gradient(135deg, rgba(0,208,156,0.14) 0%, rgba(83,103,255,0.14) 100%);
        border: 1px solid rgba(0,208,156,0.28);
        border-radius: 18px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1.25rem;
      }
      .groww-badge {
        display: inline-block;
        background: rgba(0,208,156,0.16);
        color: #00D09C;
        border: 1px solid rgba(0,208,156,0.35);
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
      }
      .kpi-card {
        background: linear-gradient(180deg, rgba(22,30,49,0.95) 0%, rgba(16,23,39,0.98) 100%);
        border: 1px solid rgba(148,163,184,0.16);
        border-radius: 14px;
        padding: 1rem 1.15rem;
        min-height: 118px;
      }
      .kpi-label { font-size: 12px; color: #94A3B8; font-weight: 600; }
      .kpi-value { font-size: 22px; color: #F8FAFC; font-weight: 800; margin-top: 6px; word-break: normal; overflow-wrap: break-word; }
      .kpi-sub { font-size: 12px; color: #94A3B8; margin-top: 6px; }
      .theme-card {
        background: rgba(19, 27, 46, 0.88);
        border: 1px solid rgba(148,163,184,0.15);
        border-radius: 12px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
      }
      .theme-card-top {
        border-color: rgba(0,208,156,0.42);
        background: linear-gradient(90deg, rgba(0,208,156,0.08) 0%, rgba(19,27,46,0.95) 100%);
      }
      .quote-card {
        background: rgba(15, 22, 37, 0.92);
        border-left: 3px solid #00D09C;
        border-radius: 8px;
        padding: 0.75rem 0.95rem;
        margin-bottom: 0.6rem;
      }
      .gate-banner {
        background: linear-gradient(90deg, rgba(245,158,11,0.12) 0%, rgba(83,103,255,0.10) 100%);
        border: 1px solid rgba(245,158,11,0.38);
        border-radius: 14px;
        padding: 1rem 1.25rem;
        margin-bottom: 1rem;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize session state
if "pipeline_data" not in st.session_state:
    st.session_state.pipeline_data = None
if "mcp_proposal" not in st.session_state:
    st.session_state.mcp_proposal = None
if "mcp_execution" not in st.session_state:
    st.session_state.mcp_execution = None

# Hero Header
st.markdown(
    """
    <div class="groww-hero">
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
        <div>
          <span class="groww-badge">RAG &amp; Context Engineering • Approval-Gated MCP</span>
          <h1 style="margin:6px 0 2px 0;font-size:1.7rem;font-weight:800;color:#FFFFFF;">
            Groww Mutual Funds — Review Intelligence Studio
          </h1>
          <p style="margin:0;color:#CBD5E1;font-size:0.9rem;">
            Public Reviews CSV &rarr; Theme Clustering &amp; Fee Signal &rarr; &le;250w Weekly Pulse &rarr; RAG Fee Explainer &rarr; Human-Approved Notes &amp; Email Draft
          </p>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar Controls
with st.sidebar:
    st.markdown("### ⚙️ Workflow Controls")
    uploaded_file = st.file_uploader("Upload Public Reviews CSV (8–12 wks)", type=["csv"])
    mf_only = st.toggle("Filter Mutual Fund Reviews Only", value=True)

    default_secret = ""
    try:
        default_secret = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        default_secret = os.getenv("GROQ_API_KEY", "")

    groq_key = st.text_input(
        "Groq API Key (Optional)",
        value=default_secret,
        type="password",
        placeholder="gsk_... (works offline if blank)",
        help="Optional: Enables Groq llama-3.3-70b-versatile synthesis on top of TF-IDF RAG retrieval.",
    )

    run_clicked = st.button("🚀 Run RAG & Review Workflow", type="primary", use_container_width=True)

    st.divider()
    st.markdown("### 📥 Sample Input CSV")
    sample_bytes = DEFAULT_REVIEWS_CSV.read_bytes()
    st.download_button(
        "Download groww_reviews_sample.csv",
        data=sample_bytes,
        file_name="groww_reviews_sample.csv",
        mime="text/csv",
        use_container_width=True,
    )

    st.markdown("### 🔗 Official n8n Workflow")
    st.caption("Import `n8n/Groww_Review_Workflow_Complete.json` into your n8n Cloud workspace.")
    n8n_path = Path(__file__).resolve().parent / "n8n" / "Groww_Review_Workflow_Complete.json"
    if n8n_path.exists():
        st.download_button(
            "Download Complete n8n JSON",
            data=n8n_path.read_bytes(),
            file_name="Groww_Review_Workflow_Complete.json",
            mime="application/json",
            use_container_width=True,
        )

if run_clicked:
    csv_text = None
    if uploaded_file is not None:
        csv_text = uploaded_file.getvalue().decode("utf-8", errors="replace")

    with st.spinner("Clustering reviews, detecting fee confusion, and retrieving official Groww docs..."):
        result = run_intelligence_pipeline(
            csv_text=csv_text,
            mf_only=mf_only,
            groq_api_key=groq_key.strip() or None,
        )
        proposal = prepare_mcp_proposals(result)
        st.session_state.pipeline_data = result
        st.session_state.mcp_proposal = proposal
        st.session_state.mcp_execution = None

# Auto-run sample on initial visit for instant live demo
if st.session_state.pipeline_data is None:
    result = run_intelligence_pipeline(csv_text=None, mf_only=True, groq_api_key=None)
    proposal = prepare_mcp_proposals(result)
    st.session_state.pipeline_data = result
    st.session_state.mcp_proposal = proposal

p = st.session_state.pipeline_data
mcp = st.session_state.mcp_proposal
fee = p["step1_intelligence"]["fee_detection"]
pulse = p["step2_weekly_pulse"]
explainer = p["step3_fee_explainer"]

# KPI Strip
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"""<div class="kpi-card">
          <div class="kpi-label">Reviews Analyzed</div>
          <div class="kpi-value">{p['meta']['analyzed_reviews_count']} / {p['meta']['total_input_reviews']}</div>
          <div class="kpi-sub">{p['meta']['date_range']['start']} &rarr; {p['meta']['date_range']['end']}</div>
        </div>""",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"""<div class="kpi-card">
          <div class="kpi-label">Themes Clustered</div>
          <div class="kpi-value" style="color:#00D09C;font-size:21px;">{len(p['step1_intelligence']['themes'])} Themes</div>
          <div class="kpi-sub">Top 3 ranked by impact</div>
        </div>""",
        unsafe_allow_html=True,
    )
with c3:
    short_fee_card = fee['identified_fee_issue'].split('(')[0].strip()
    st.markdown(
        f"""<div class="kpi-card" style="border-color:rgba(245,158,11,0.38);">
          <div class="kpi-label" style="color:#FBBF24;">Detected Fee Confusion</div>
          <div class="kpi-value" style="font-size:15px;line-height:1.3;">{short_fee_card}</div>
          <div class="kpi-sub" style="color:#FCD34D;">{fee['mention_count']} reviews • {fee['thumbs_up_impact']} helpful votes</div>
        </div>""",
        unsafe_allow_html=True,
    )
with c4:
    gate_status = "APPROVED" if st.session_state.mcp_execution else "PENDING"
    gate_color = "#00D09C" if st.session_state.mcp_execution else "#FBBF24"
    gate_sub = f"Executed • {mcp['proposal_id']}" if st.session_state.mcp_execution else f"Awaiting Gate • {mcp['proposal_id']}"
    st.markdown(
        f"""<div class="kpi-card">
          <div class="kpi-label">MCP Approval Gate</div>
          <div class="kpi-value" style="font-size:20px;color:{gate_color};">{gate_status}</div>
          <div class="kpi-sub">{gate_sub}</div>
        </div>""",
        unsafe_allow_html=True,
    )

st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)

# Main Tabs
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "📊 Step 1: Review Intelligence",
        "📝 Step 2 & 3: Pulse + RAG Explainer",
        "🛡️ Step 4: MCP Approval Gate",
        "📂 Outputs & Audit Trail",
    ]
)

with tab1:
    col_left, col_right = st.columns([1.25, 1])
    with col_left:
        st.subheader("Clustered Customer Themes (Max 5) & Top 3")
        for idx, t in enumerate(p["step1_intelligence"]["themes"]):
            is_top3 = idx < 3
            tag = f"TOP {idx+1}" if is_top3 else f"THEME {idx+1}"
            tag_bg = "#00D09C" if is_top3 else "#334155"
            tag_fg = "#0B101B" if is_top3 else "#E2E8F0"
            cls = "theme-card theme-card-top" if is_top3 else "theme-card"
            st.markdown(
                f"""<div class="{cls}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                    <div>
                      <span style="background:{tag_bg};color:{tag_fg};font-size:11px;font-weight:800;padding:2px 8px;border-radius:6px;margin-right:6px;">{tag}</span>
                      <strong style="color:#FFFFFF;font-size:14px;">{t['theme_name']}</strong>
                    </div>
                    <span style="font-size:12px;color:#CBD5E1;font-weight:600;">{t['review_count']} reviews ({t['share_pct']}%) • ★ {t['avg_rating']}</span>
                  </div>
                  <p style="margin:6px 0 0 0;font-size:12.5px;color:#94A3B8;">{t['summary']}</p>
                </div>""",
                unsafe_allow_html=True,
            )

    with col_right:
        st.subheader("3 Verbatim User Quotes")
        for q in p["step1_intelligence"]["quotes"]:
            st.markdown(
                f"""<div class="quote-card">
                  <div style="display:flex;justify-content:space-between;font-size:11px;color:#94A3B8;margin-bottom:4px;">
                    <span style="color:#00D09C;font-weight:700;">{q['review_id']} • {q['theme_name']}</span>
                    <span>★ {q['rating']} • 👍 {q['thumbs_up']}</span>
                  </div>
                  <div style="font-size:13px;font-style:italic;color:#E2E8F0;">"{q['quote']}"</div>
                </div>""",
                unsafe_allow_html=True,
            )

        st.subheader("Fee Confusion Evidence")
        st.warning(
            f"**{fee['identified_fee_issue']}** — detected across **{fee['mention_count']} reviews** "
            f"(`{', '.join(fee['evidence_review_ids'][:6])}`)."
        )

    with st.expander("Preview Tagged Reviews Table"):
        df_preview = pd.DataFrame(p["step1_intelligence"]["reviews_preview"])
        if not df_preview.empty:
            st.dataframe(
                df_preview[["review_id", "review_date", "rating", "thumbs_up", "theme_id", "review_text"]],
                use_container_width=True,
                hide_index=True,
            )

with tab2:
    col_p, col_e = st.columns(2)
    with col_p:
        wc = pulse["word_count"]
        st.subheader("Step 2 — Weekly Product Pulse (Internal)")
        if wc <= 250:
            st.success(f"Word Count Check Passed: **{wc} / 250 words** ({pulse['generator']})")
        else:
            st.error(f"Word Count Exceeded: **{wc} / 250 words**")
        st.markdown(pulse["markdown"])
        st.download_button(
            "Download Weekly Pulse (.md)",
            data=pulse["markdown"].encode("utf-8"),
            file_name="weekly_product_pulse.md",
            mime="text/markdown",
        )

    with col_e:
        st.subheader(f"Step 3 — {explainer['title']}")
        st.info(f"**{len(explainer['bullets'])} / 6 Neutral Bullets** • Last checked: `{explainer['last_checked']}`")
        for b in explainer["bullets"]:
            st.markdown(f"- {b}")
        st.markdown("**Official Source Links (2):**")
        for link in explainer["source_links"]:
            st.markdown(f"- [{link['title']}]({link['url']})")

        with st.expander("🔍 Inspect Retrieved RAG Chunks & Cosine Similarity Scores"):
            for chunk in p["rag_context"]["retrieved_chunks"]:
                st.markdown(
                    f"**`{chunk['chunk_id']}`** (similarity: `{chunk['score']}`) — {chunk['text']}"
                )

with tab3:
    st.markdown(
        """<div class="gate-banner">
          <strong style="color:#FBBF24;font-size:14px;">🛡️ Human-in-the-Loop MCP Approval Gate</strong>
          <p style="margin:4px 0 0 0;font-size:13px;color:#E2E8F0;">
            No external document append or email draft is executed until you review and approve the staged MCP tool calls below.
          </p>
        </div>""",
        unsafe_allow_html=True,
    )

    reviewer_name = st.text_input("Approver Name / Role", value="Product & Support Lead")
    webhook_url = st.text_input(
        "Optional n8n / Zapier Webhook URL (dispatched ONLY after approval)",
        placeholder="https://mohinisolanki.app.n8n.cloud/webhook/... (optional)",
    )

    g1, g2 = st.columns(2)
    with g1:
        approve_notes = st.checkbox("Approve MCP Tool 1: `append_to_notes_doc`", value=True)
        st.json(mcp["actions"]["append_to_notes_doc"]["arguments"])

    with g2:
        approve_email = st.checkbox("Approve MCP Tool 2: `create_email_draft` (NO AUTO-SEND)", value=True)
        email_args = mcp["actions"]["create_email_draft"]["arguments"]
        edited_subject = st.text_input("Email Draft Subject", value=email_args["subject"])
        edited_body = st.text_area("Email Draft Body", value=email_args["body"], height=280)

    b1, b2 = st.columns([1, 1])
    with b1:
        if st.button("✅ Approve & Execute Selected MCP Actions", type="primary", use_container_width=True):
            exec_res = execute_approved_mcp(
                proposal_id=mcp["proposal_id"],
                approve_notes=approve_notes,
                approve_email=approve_email,
                edited_subject=edited_subject,
                edited_body=edited_body,
                reviewer_name=reviewer_name,
                webhook_url=webhook_url.strip() or None,
            )
            st.session_state.mcp_execution = exec_res
            st.success("Approved MCP actions executed! Notes entry appended & Email draft saved (auto-send: false).")
            st.rerun()
    with b2:
        if st.button("❌ Reject All Pending Actions", use_container_width=True):
            exec_res = execute_approved_mcp(
                proposal_id=mcp["proposal_id"],
                approve_notes=False,
                approve_email=False,
                reviewer_name=reviewer_name,
            )
            st.session_state.mcp_execution = exec_res
            st.warning("All pending MCP actions rejected and logged in audit trail.")

with tab4:
    persisted = get_persisted_state()
    o1, o2 = st.columns(2)
    with o1:
        st.subheader("Appended Notes / Doc (`outputs/notes_doc.md`)")
        if persisted["notes_md"]:
            st.markdown(persisted["notes_md"])
            st.download_button(
                "Download notes_doc.md",
                data=persisted["notes_md"].encode("utf-8"),
                file_name="notes_doc.md",
                mime="text/markdown",
            )
        else:
            st.info("Not yet appended. Approve MCP Tool 1 in the MCP Approval Gate tab.")

    with o2:
        st.subheader("Saved Email Draft (Not Sent)")
        if persisted["email_draft"]:
            d = persisted["email_draft"]
            st.caption(f"Status: `{d.get('draft_status')}` | Auto-Send: `{d.get('auto_send')}`")
            st.text_input("Subject", value=d.get("subject", ""), disabled=True)
            st.text_area("Body", value=d.get("body", ""), height=260, disabled=True)
            st.download_button(
                "Download email_draft.json",
                data=json.dumps(d, indent=2).encode("utf-8"),
                file_name="email_draft.json",
                mime="application/json",
            )
        else:
            st.info("Not yet created. Approve MCP Tool 2 in the MCP Approval Gate tab.")

    st.subheader("MCP Audit Log")
    if persisted["audit_log"]:
        st.dataframe(pd.DataFrame(persisted["audit_log"][::-1]), use_container_width=True, hide_index=True)
