from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUTS_DIR = BASE_DIR / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

NOTES_MD_PATH = OUTPUTS_DIR / "notes_doc.md"
NOTES_JSON_PATH = OUTPUTS_DIR / "notes_doc_log.json"
EMAIL_DRAFT_MD_PATH = OUTPUTS_DIR / "email_draft.md"
EMAIL_DRAFT_JSON_PATH = OUTPUTS_DIR / "email_draft.json"
WEEKLY_PULSE_MD_PATH = OUTPUTS_DIR / "weekly_product_pulse.md"
FEE_EXPLAINER_MD_PATH = OUTPUTS_DIR / "fee_explainer.md"
AUDIT_LOG_PATH = OUTPUTS_DIR / "mcp_audit_log.json"

# In-memory store for pending approval requests
PENDING_PROPOSALS: dict[str, dict[str, Any]] = {}

MCP_TOOL_SCHEMAS = [
    {
        "name": "append_to_notes_doc",
        "description": "Approval-gated MCP tool that appends the structured weekly product pulse and RAG fee explainer to internal Notes/Doc.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string"},
                "top_themes": {"type": "array", "items": {"type": "string"}},
                "weekly_pulse": {"type": "string"},
                "identified_fee_issue": {"type": "string"},
                "explanation_bullets": {"type": "array", "items": {"type": "string"}},
                "source_links": {"type": "array", "items": {"type": "string"}},
            },
            "required": [
                "date",
                "top_themes",
                "weekly_pulse",
                "identified_fee_issue",
                "explanation_bullets",
                "source_links",
            ],
        },
    },
    {
        "name": "create_email_draft",
        "description": "Approval-gated MCP tool that creates a Gmail/Email draft containing the Weekly Product Pulse and reusable Support Fee Explainer snippet. Never auto-sends.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "auto_send": {"type": "boolean", "const": False},
            },
            "required": ["subject", "body", "auto_send"],
        },
    },
]


def _append_audit(entry: dict[str, Any]) -> None:
    existing: list[dict[str, Any]] = []
    if AUDIT_LOG_PATH.exists():
        try:
            existing = json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    existing.append(entry)
    AUDIT_LOG_PATH.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")


def prepare_mcp_proposals(pipeline_result: dict[str, Any]) -> dict[str, Any]:
    proposal_id = f"mcp-{uuid.uuid4().hex[:8]}"
    gen_date = pipeline_result["meta"]["generated_date"]
    top_themes = [t["theme_name"] for t in pipeline_result["step1_intelligence"]["top_3_themes"]]
    weekly_pulse = pipeline_result["step2_weekly_pulse"]["markdown"]
    fee_issue = pipeline_result["step1_intelligence"]["fee_detection"]["identified_fee_issue"]
    explainer = pipeline_result["step3_fee_explainer"]
    source_urls = [s["url"] for s in explainer["source_links"]]

    notes_payload = {
        "date": gen_date,
        "top_themes": top_themes,
        "weekly_pulse": weekly_pulse,
        "identified_fee_issue": fee_issue,
        "explanation_bullets": explainer["bullets"],
        "source_links": source_urls,
    }

    bullets_block = "\n".join(f"- {b}" for b in explainer["bullets"])
    sources_block = "\n".join(f"- {s['title']}: {s['url']}" for s in explainer["source_links"])
    short_fee = "Exit Load & Redemption Fee Clarification" if "exit load" in fee_issue.lower() else fee_issue[:48]
    email_subject = f"Weekly Product Pulse + Customer Clarification — {gen_date} ({short_fee})"
    email_body = f"""Hi Product & Support Teams,

Below is this week's Groww Mutual Funds Product Pulse alongside a verified, reusable Support snippet addressing the top fee confusion detected in recent customer reviews.

============================================================
PART 1: WEEKLY PRODUCT PULSE (INTERNAL)
============================================================
{weekly_pulse}

============================================================
PART 2: REUSABLE SUPPORT SNIPPET — {explainer['title'].upper()}
============================================================
{bullets_block}

Official Sources:
{sources_block}

Last checked: {explainer['last_checked']}

---
Note: Saved as DRAFT via approval-gated MCP workflow (auto-send disabled)."""

    email_payload = {
        "to": "mf-product-pulse@groww-internal.example, support-leads@groww-internal.example",
        "subject": email_subject,
        "body": email_body,
        "auto_send": False,
    }

    proposal = {
        "proposal_id": proposal_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "PENDING_APPROVAL",
        "tool_schemas": MCP_TOOL_SCHEMAS,
        "actions": {
            "append_to_notes_doc": {
                "tool_name": "append_to_notes_doc",
                "status": "PENDING_APPROVAL",
                "arguments": notes_payload,
            },
            "create_email_draft": {
                "tool_name": "create_email_draft",
                "status": "PENDING_APPROVAL",
                "arguments": email_payload,
            },
        },
    }
    PENDING_PROPOSALS[proposal_id] = proposal
    _append_audit(
        {
            "timestamp": proposal["created_at"],
            "proposal_id": proposal_id,
            "event": "MCP_APPROVAL_GATE_CREATED",
            "status": "PENDING_APPROVAL",
            "tools": ["append_to_notes_doc", "create_email_draft"],
        }
    )
    return proposal


def execute_approved_mcp(
    proposal_id: str,
    approve_notes: bool = True,
    approve_email: bool = True,
    edited_subject: str | None = None,
    edited_body: str | None = None,
    reviewer_name: str = "Product & Support Lead",
    webhook_url: str | None = None,
) -> dict[str, Any]:
    proposal = PENDING_PROPOSALS.get(proposal_id)
    if not proposal:
        raise ValueError(f"Proposal '{proposal_id}' not found. Run analysis first.")

    now_iso = datetime.now(timezone.utc).isoformat()
    results: dict[str, Any] = {
        "proposal_id": proposal_id,
        "reviewed_by": reviewer_name,
        "reviewed_at": now_iso,
        "executed_tools": {},
    }

    # Tool 1: Append to Notes/Doc
    notes_action = proposal["actions"]["append_to_notes_doc"]
    if approve_notes:
        payload = notes_action["arguments"]

        # Persist Weekly Pulse & Fee Explainer standalone deliverables
        WEEKLY_PULSE_MD_PATH.write_text(payload["weekly_pulse"] + "\n", encoding="utf-8")
        bullets_md = "\n".join(f"- {b}" for b in payload["explanation_bullets"][:6])
        links_md = "\n".join(f"- {u}" for u in payload["source_links"][:2])
        fee_explainer_md = f"""### Customer Fee Explainer — {payload['identified_fee_issue']}

{bullets_md}

**Official Sources:**
{links_md}

Last checked: {payload['date']}
"""
        FEE_EXPLAINER_MD_PATH.write_text(fee_explainer_md, encoding="utf-8")

        # Append to structured JSON log
        logs: list[dict[str, Any]] = []
        if NOTES_JSON_PATH.exists():
            try:
                logs = json.loads(NOTES_JSON_PATH.read_text(encoding="utf-8"))
            except Exception:
                logs = []
        entry_record = {**payload, "appended_at": now_iso, "approved_by": reviewer_name}
        logs.append(entry_record)
        NOTES_JSON_PATH.write_text(json.dumps(logs, indent=2, ensure_ascii=False), encoding="utf-8")

        # Append to Markdown Notes/Doc
        bullets_md = "\n".join(f"- {b}" for b in payload["explanation_bullets"])
        links_md = "\n".join(f"- {u}" for u in payload["source_links"])
        themes_md = ", ".join(payload["top_themes"])
        md_entry = f"""
---

## Weekly Product Intelligence Entry — {payload['date']}
- **Approved By:** {reviewer_name}
- **Top 3 Themes:** {themes_md}
- **Identified Fee Issue:** {payload['identified_fee_issue']}

### Weekly Product Pulse
{payload['weekly_pulse']}

### Standardized Fee Explainer
{bullets_md}

**Official Sources:**
{links_md}
"""
        if not NOTES_MD_PATH.exists():
            NOTES_MD_PATH.write_text("# Groww Mutual Funds — Product & Support Weekly Notes\n" + md_entry, encoding="utf-8")
        else:
            with open(NOTES_MD_PATH, "a", encoding="utf-8") as f:
                f.write(md_entry)

        notes_action["status"] = "EXECUTED"
        results["executed_tools"]["append_to_notes_doc"] = {
            "status": "EXECUTED",
            "file_path": str(NOTES_MD_PATH),
            "json_path": str(NOTES_JSON_PATH),
            "appended_entry": entry_record,
        }
        _append_audit(
            {
                "timestamp": now_iso,
                "proposal_id": proposal_id,
                "tool": "append_to_notes_doc",
                "status": "APPROVED_AND_EXECUTED",
                "approved_by": reviewer_name,
            }
        )
    else:
        notes_action["status"] = "REJECTED"
        results["executed_tools"]["append_to_notes_doc"] = {"status": "REJECTED_BY_USER"}
        _append_audit(
            {
                "timestamp": now_iso,
                "proposal_id": proposal_id,
                "tool": "append_to_notes_doc",
                "status": "REJECTED",
                "approved_by": reviewer_name,
            }
        )

    # Tool 2: Create Email Draft (Never Auto-Send)
    email_action = proposal["actions"]["create_email_draft"]
    if approve_email:
        email_payload = dict(email_action["arguments"])
        if edited_subject is not None and edited_subject.strip():
            email_payload["subject"] = edited_subject.strip()
        if edited_body is not None and edited_body.strip():
            email_payload["body"] = edited_body.strip()
        email_payload["auto_send"] = False
        email_payload["draft_status"] = "DRAFT_CREATED_NOT_SENT"
        email_payload["created_at"] = now_iso
        email_payload["approved_by"] = reviewer_name

        EMAIL_DRAFT_JSON_PATH.write_text(json.dumps(email_payload, indent=2, ensure_ascii=False), encoding="utf-8")
        draft_md = f"""# Email Draft (Not Sent)

- **To:** {email_payload['to']}
- **Subject:** {email_payload['subject']}
- **Auto-Send:** `false` (Draft Only)
- **Approved By:** {reviewer_name}
- **Created At:** {now_iso}

---

{email_payload['body']}
"""
        EMAIL_DRAFT_MD_PATH.write_text(draft_md, encoding="utf-8")
        email_action["status"] = "EXECUTED"
        results["executed_tools"]["create_email_draft"] = {
            "status": "EXECUTED",
            "auto_send": False,
            "file_path": str(EMAIL_DRAFT_MD_PATH),
            "json_path": str(EMAIL_DRAFT_JSON_PATH),
            "draft": email_payload,
        }
        _append_audit(
            {
                "timestamp": now_iso,
                "proposal_id": proposal_id,
                "tool": "create_email_draft",
                "status": "APPROVED_AND_EXECUTED_DRAFT_ONLY",
                "approved_by": reviewer_name,
            }
        )
    else:
        email_action["status"] = "REJECTED"
        results["executed_tools"]["create_email_draft"] = {"status": "REJECTED_BY_USER"}
        _append_audit(
            {
                "timestamp": now_iso,
                "proposal_id": proposal_id,
                "tool": "create_email_draft",
                "status": "REJECTED",
                "approved_by": reviewer_name,
            }
        )

    # Optional external MCP / n8n / Zapier webhook forwarding after human approval
    if webhook_url and webhook_url.strip().startswith(("http://", "https://")) and (approve_notes or approve_email):
        try:
            resp = requests.post(
                webhook_url.strip(),
                json={
                    "proposal_id": proposal_id,
                    "approved_by": reviewer_name,
                    "notes_payload": notes_action["arguments"] if approve_notes else None,
                    "email_draft_payload": email_action["arguments"] if approve_email else None,
                },
                timeout=8,
            )
            results["webhook_dispatch"] = {"ok": resp.ok, "status_code": resp.status_code}
        except Exception as exc:
            results["webhook_dispatch"] = {"ok": False, "error": str(exc)}

    proposal["status"] = "COMPLETED"
    return results


def get_persisted_state() -> dict[str, Any]:
    notes_md = NOTES_MD_PATH.read_text(encoding="utf-8") if NOTES_MD_PATH.exists() else ""
    notes_log = json.loads(NOTES_JSON_PATH.read_text(encoding="utf-8")) if NOTES_JSON_PATH.exists() else []
    email_draft = json.loads(EMAIL_DRAFT_JSON_PATH.read_text(encoding="utf-8")) if EMAIL_DRAFT_JSON_PATH.exists() else None
    audit_log = json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8")) if AUDIT_LOG_PATH.exists() else []
    return {
        "notes_md": notes_md,
        "notes_log": notes_log,
        "email_draft": email_draft,
        "audit_log": audit_log[-20:],
    }
