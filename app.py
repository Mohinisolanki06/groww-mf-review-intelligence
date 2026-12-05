from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route

from backend.engine import DEFAULT_REVIEWS_CSV, run_intelligence_pipeline
from backend.mcp_tools import (
    OUTPUTS_DIR,
    execute_approved_mcp,
    get_persisted_state,
    prepare_mcp_proposals,
)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"


async def homepage(request: Request) -> HTMLResponse:
    html = (TEMPLATES_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)


async def api_health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "product": "Groww Mutual Funds Review Intelligence"})


async def api_run_workflow(request: Request) -> JSONResponse:
    content_type = request.headers.get("content-type", "")
    csv_text: str | None = None
    mf_only = True
    groq_api_key = os.getenv("GROQ_API_KEY") or None

    if "multipart/form-data" in content_type:
        form = await request.form()
        mf_only = str(form.get("mf_only", "true")).lower() == "true"
        key_val = str(form.get("groq_api_key", "")).strip()
        if key_val:
            groq_api_key = key_val
        upload = form.get("file")
        if upload is not None and hasattr(upload, "read"):
            raw = await upload.read()
            if raw:
                csv_text = raw.decode("utf-8", errors="replace")
    else:
        try:
            body = await request.json()
        except Exception:
            body = {}
        mf_only = bool(body.get("mf_only", True))
        if body.get("groq_api_key"):
            groq_api_key = str(body["groq_api_key"]).strip()
        if body.get("csv_text"):
            csv_text = str(body["csv_text"])

    pipeline_result = run_intelligence_pipeline(
        csv_text=csv_text,
        mf_only=mf_only,
        groq_api_key=groq_api_key,
    )
    proposal = prepare_mcp_proposals(pipeline_result)
    state = get_persisted_state()

    return JSONResponse(
        {
            "pipeline": pipeline_result,
            "mcp_proposal": proposal,
            "persisted": state,
        }
    )


async def api_approve_mcp(request: Request) -> JSONResponse:
    body: dict[str, Any] = await request.json()
    proposal_id = str(body.get("proposal_id", ""))
    if not proposal_id:
        return JSONResponse({"error": "proposal_id is required"}, status_code=400)

    try:
        result = execute_approved_mcp(
            proposal_id=proposal_id,
            approve_notes=bool(body.get("approve_notes", True)),
            approve_email=bool(body.get("approve_email", True)),
            edited_subject=body.get("edited_subject"),
            edited_body=body.get("edited_body"),
            reviewer_name=str(body.get("reviewer_name") or "Product & Support Lead"),
            webhook_url=body.get("webhook_url"),
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)

    return JSONResponse({"execution": result, "persisted": get_persisted_state()})


async def api_state(request: Request) -> JSONResponse:
    return JSONResponse(get_persisted_state())


async def api_sample_csv(request: Request) -> FileResponse:
    return FileResponse(
        DEFAULT_REVIEWS_CSV,
        media_type="text/csv",
        filename="groww_reviews_sample.csv",
    )


async def api_download_output(request: Request) -> FileResponse:
    filename = request.path_params["filename"]
    allowed = {
        "weekly_product_pulse.md",
        "notes_doc.md",
        "notes_doc_log.json",
        "email_draft.md",
        "email_draft.json",
        "mcp_audit_log.json",
    }
    if filename not in allowed:
        return JSONResponse({"error": "File not found"}, status_code=404)
    target = OUTPUTS_DIR / filename
    if not target.exists():
        return JSONResponse({"error": "Run and approve MCP actions first to generate this file."}, status_code=404)
    return FileResponse(target, filename=filename)


routes = [
    Route("/", homepage, methods=["GET"]),
    Route("/api/health", api_health, methods=["GET"]),
    Route("/api/run", api_run_workflow, methods=["POST"]),
    Route("/api/mcp/approve", api_approve_mcp, methods=["POST"]),
    Route("/api/state", api_state, methods=["GET"]),
    Route("/api/sample-csv", api_sample_csv, methods=["GET"]),
    Route("/api/outputs/{filename:str}", api_download_output, methods=["GET"]),
]

app = Starlette(debug=False, routes=routes)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
