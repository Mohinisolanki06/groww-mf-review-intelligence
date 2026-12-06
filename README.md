# Groww Mutual Funds — Review Intelligence, RAG Fee Explainer & Approval-Gated MCP

An end-to-end **RAG & Context Engineering** workflow for **Groww Mutual Funds** that transforms 8–12 weeks of raw customer app reviews into:
1. **Review Intelligence Layer** (clusters reviews into max 5 themes, ranks top 3 themes, extracts 3 verbatim user quotes, and detects the primary recurring fee confusion).
2. **Weekly Product Pulse** (`<= 250` words internal PM update with themes, quotes, key observation, and 3 product action ideas).
3. **RAG-Powered Fee Explainer** (retrieves official Groww pricing/exit-load documentation chunks via TF-IDF cosine similarity and generates `<= 6` neutral, facts-only bullets + 2 official links + `Last checked: <date>`).
4. **Approval-Gated MCP Actions** (human-in-the-loop approval gate before executing `append_to_notes_doc` and `create_email_draft` with `auto_send: false`).

---

## Identified Fee Issue from Reviews
- **Primary Confusion:** **Exit Load Misunderstanding on Mutual Fund Redemptions & Switches** (`14` review matches / `50.0%` of analyzed reviews, `915` helpful votes in `data/groww_reviews_sample.csv`).
- **Root Cause:** Users equate Groww's **"0% commission / ₹0 platform fee"** messaging with zero redemption charges and miss:
  1. Exit load is levied by the **AMC**, not Groww.
  2. SIP redemptions follow **FIFO per installment**, so recent SIP installments incur exit load even if the SIP started >1 year ago.
  3. **Mutual fund switches** (even within the same AMC) count as a redemption + purchase and trigger exit load if within the holding window.

---

## Where MCP Approval Happens
1. **Live Streamlit Cloud App (`streamlit_app.py`):**
   - Live Prototype: https://mohinisolanki06-groww-mf-review-intelligen-streamlit-app-tw1qct.streamlit.app/
   - GitHub Repo: https://github.com/Mohinisolanki06/groww-mf-review-intelligence
   - In **Workspace → Tab 2 (`2. Outputs & Approval`)**, nothing is saved until the user clicks **`Approve & Save Drafts`**.
   - Toggle **`Engineering Inspector`** in the workspace footer to inspect retrieved RAG chunks, MCP tool schemas (`append_to_notes_doc`, `create_email_draft`), and raw JSON payloads.
2. **Custom Starlette Dashboard (`app.py` + `templates/index.html`):**
   - Running `/api/run` executes Steps 1–3 and **halts** at `prepare_mcp_proposals()` (`status: "PENDING_APPROVAL"`).
   - Nothing is written to `outputs/notes_doc.md` or `outputs/email_draft.md` until the user inspects/edits the payloads in the **Human-in-the-Loop MCP Gate** section and clicks **Approve & Execute Selected MCP Actions** (`/api/mcp/approve`).
3. **n8n Workflow (`n8n/Groww_Review_Workflow_Complete.json`):**
   - After `Stage MCP Tool Payloads`, the workflow pauses at **`Approval Gate (Human-in-the-Loop)`** (`n8n-nodes-base.wait` webhook) and routes through **`IF Approved?`** before executing `MCP Action 1: Append to Google Doc` and `MCP Action 2: Create Gmail Draft (No Auto-Send)`.

---

## How to Run the Modern Web App

### Prerequisites
- Python 3.10+ (tested on Python 3.15.2)
- Installed packages: `starlette`, `uvicorn`, `scikit-learn`, `numpy`, `requests`, `python-multipart` (optional: `groq` if using a Groq API key)

### Start the Streamlit App (for Streamlit Community Cloud)
```powershell
cd "C:\Users\Dr. Mohini Solanki\.gemini\antigravity\scratch\groww-review-intelligence"
streamlit run streamlit_app.py
```

### Start the Custom FastAPI/Starlette Dashboard
```powershell
cd "C:\Users\Dr. Mohini Solanki\.gemini\antigravity\scratch\groww-review-intelligence"
python app.py
```
Then open: **http://127.0.0.1:8765**

### Using the Dashboard
1. Use the built-in 8–12 week dataset (`data/groww_reviews_sample.csv`) or upload any public Groww reviews CSV (`review_id, review_date, star_rating, review_text, thumbs_up, app_version, source`).
2. Optionally paste a `GROQ_API_KEY` (`gsk_...`) to synthesize via Groq `llama-3.3-70b-versatile`, or leave blank to use the deterministic RAG & Context-Engineered synthesizer.
3. Click **Run RAG & Review Workflow**.
4. Inspect Step 1 themes/quotes, Step 2 word-count-checked Pulse (`<= 250` words), and Step 3 retrieved RAG chunks + official links.
5. In **Step 4: MCP Approval Gate**, review/edit the Notes payload and Email Draft, then click **Approve & Execute Selected MCP Actions**.
6. View and download generated deliverables from the UI or `outputs/`.

---

## Fixes Applied to `Groww Review Workflow 2.json` (n8n)
Your original draft in `Groww Review Workflow 2.json` was upgraded in `n8n/Groww_Review_Workflow_Complete.json`:
1. **Fixed JSON Parser Mismatch:** Replaced `Code in JavaScript1` (which expected non-existent `result.review_id` / `result.theme`) with `Parse Step 1 JSON` matching the actual LLM output schema.
2. **Removed Contradictory Pulse Rule:** Removed `"Mention that no genuine fee-related complaint was identified"` from `Basic LLM Chain1` and connected the actual detected `fee_issue`.
3. **Context Window Protection:** Sorted and capped prioritized MF reviews (`slice(0, 60)`) + aggregated `fee_keyword_counts` so Groq does not exceed token limits.
4. **Completed RAG Chain:** Connected `RAG Source 1: Groww MF Pricing` + `RAG Source 2: Groww Exit Load Guide` into `Build RAG Context Payload` -> `Step 3: RAG Fee Explainer LLM`.
5. **Added Approval Gate & Final Actions:** Added `Approval Gate (Human-in-the-Loop)` -> `IF Approved?` -> `Append to Google Doc` + `Create Gmail Draft (No Auto-Send)`.

---

## Deliverables Directory
- `data/groww_reviews_sample.csv` — 8–12 weeks Groww MF reviews sample (28 reviews)
- `sources.md` — Official Groww source URLs (5 verified URLs)
- `outputs/weekly_product_pulse.md` — Weekly Product Pulse (`<= 250` words)
- `outputs/notes_doc.md` & `outputs/notes_doc_log.json` — Appended Notes/Doc entry
- `outputs/email_draft.md` & `outputs/email_draft.json` — Saved Email Draft (no auto-send)
- `outputs/mcp_audit_log.json` — Approval-gated MCP execution log
- `n8n/Groww_Review_Workflow_Complete.json` — Complete importable n8n workflow
