Groww Review Intelligence – AI-Powered Customer Feedback & Product Analytics

An end-to-end Product Management portfolio project that transforms public customer reviews into actionable product insights using Python, AI/LLMs, Streamlit and n8n automation.

1. Live Project

Live Dashboard:
https://mohinisolanki06-groww-mf-review-intelligen-streamlit-app-tw1qct.streamlit.app/

GitHub Repository:
https://github.com/Mohinisolanki06/groww-review-intelligence

n8n Workflow:
See `n8n/Groww_Review_Workflow_Complete.json` (and `Groww_Review_Workflow_Complete.json`) in this repository.

## Finalized Fee Issue (RAG & Context Engineering Milestone)
- **Identified Fee Issue:** **Exit Load Misunderstanding on Mutual Fund Redemptions & Switches** (`14` review matches / `50.0%` of MF sample reviews, `915` helpful votes in `data/groww_reviews_sample.csv`).
- **Root Cause:** Users equate Groww's **"0% commission / ₹0 platform fee"** messaging with zero redemption charges and miss:
  1. Exit load is levied by the **AMC**, not Groww.
  2. SIP redemptions follow **FIFO per installment**, so recent SIP installments incur exit load even if the SIP started >1 year ago.
  3. **Mutual fund switches** (even within the same AMC) count as a redemption + purchase and trigger exit load if within the holding window.
- **Standardized Explainer:** 6 neutral, facts-only bullets grounded in official Groww pages (`https://groww.in/p/exit-load`, `https://groww.in/pricing/mutual-funds`), `Last checked: 2026-12-06`.

## Where MCP Approval Happens
1. **Live Streamlit Cloud App (`streamlit_app.py`):**
   - In **Workspace → Tab 2 (`2. Outputs & Approval`)**, nothing is saved until the user clicks **`Approve & Save Drafts`**.
   - Toggle **`Engineering Inspector`** in the workspace footer to inspect retrieved RAG chunks, MCP tool schemas (`append_to_notes_doc`, `create_email_draft`), and raw JSON payloads.
2. **Custom Starlette Dashboard (`app.py` + `templates/index.html`):**
   - Halts at `prepare_mcp_proposals()` (`status: "PENDING_APPROVAL"`) until the user approves in the **Human-in-the-Loop MCP Gate** (`/api/mcp/approve`).
3. **n8n Workflow (`n8n/Groww_Review_Workflow_Complete.json`):**
   - Pauses at **`Approval Gate (Human-in-the-Loop)`** (`n8n-nodes-base.wait` webhook) and routes through **`IF Approved?`** before executing `MCP Action 1: Append to Google Doc` and `MCP Action 2: Create Gmail Draft (No Auto-Send)`.

2. Problem Statement

Digital investment platforms receive thousands of customer reviews. Manually analysing this feedback makes it difficult for product teams to identify recurring customer pain points, understand customer sentiment and prioritise product improvements.

This project demonstrates how AI-powered feedback analysis can help Product Managers convert unstructured customer feedback into structured product intelligence.

3. Project Objectives

* Analyse 1,000 public Groww app reviews.
* Identify recurring customer problems and themes.
* Understand customer sentiment and ratings.
* Validate selected AI-generated insights against original reviews.
* Identify product improvement opportunities.
* Automate review-level analysis using n8n.
* Generate a Weekly Product Pulse report.

4. Technology Stack

Technology	Purpose
Python	Data processing and analysis
Pandas	Data cleaning and transformation
Groq API	LLM-based review analysis
Streamlit	Interactive dashboard
n8n	Workflow automation
Google Drive	Input and output file storage
GitHub	Version control and documentation

5. Project Architecture

Phase 1 – Data Collection and Analysis

1. Collected 1,000 public Google Play Store reviews.
2. Cleaned and structured review data using Python.
3. Processed review batches using an LLM.
4. Consolidated recurring customer themes.
5. Validated selected review evidence.
6. Created a customer feedback intelligence dashboard.

Phase 2 – AI Automation using n8n

Workflow:

Manual Trigger → Google Drive Download → Extract From File → JavaScript Processing → Loop Over Items → Basic LLM Chain → JavaScript Output Processing → Convert to File → Google Drive Upload.

The AI analysis captures:

* Review ID
* Customer rating
* Customer theme
* Customer problem
* Customer impact
* Product opportunity

The workflow also supports structured product insight generation and Weekly Product Pulse reporting.

6. Customer Insights

Six major customer themes identified:

1. Customer Support Experience
2. Trust and Financial Concerns
3. Pricing and Fee Transparency
4. App Performance and Reliability
5. Feature and Usability Requests
6. Update Communication

Validated Evidence Summary

Theme	Review Records
Pricing and Fee Transparency	20
Customer Support	14
Feature and Usability	12
Trust	11
App Performance	6
Update Communication	1
Total	64

These represent 64 theme-review records from 60 unique selected reviews, not 64 unique customers.

7. Product Opportunities

Based on the selected customer feedback evidence:

Opportunity 1 – Customer Support
Improve ticket ownership, resolution tracking and communication.

Opportunity 2 – Fee Transparency
Improve visibility of estimated and itemised transaction charges.

Opportunity 3 – App Performance
Investigate reported login issues, chart latency and reliability concerns.

These are proposed product opportunities, not confirmed root causes.

8. Weekly Product Pulse

The project includes an AI-generated Weekly Product Pulse summarising:

* Recurring customer themes
* Customer pain points
* Supporting review evidence
* Product opportunities
* Recommended areas for investigation

9. Methodology and Limitations

* Analysis uses 1,000 publicly available app reviews.
* AI-generated classifications were reviewed against selected original reviews.
* The validated evidence set is not statistically representative of all Groww customers.
* Customer allegations are treated as unverified statements.
* Product opportunities require further validation before implementation.
* The project does not provide investment recommendations.

10. Run the Dashboard Locally

Install dependencies:

pip install -r requirements.txt

Run:

streamlit run streamlit_app.py

11. Project Deliverables

* Interactive Streamlit dashboard
* Python-based review analysis
* Validated customer theme summary
* n8n workflow JSON backup
* AI-generated structured review analysis
* Weekly Product Pulse report
* Product opportunities and recommendations

12. Author

Dr. Mohini Solanki
Product Management Portfolio Project

Focus: Customer Feedback Intelligence, Product Analytics, AI Automation and Product Discovery.
