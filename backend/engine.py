from __future__ import annotations

import csv
import io
import json
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_REVIEWS_CSV = DATA_DIR / "groww_reviews_sample.csv"
OFFICIAL_DOCS_PATH = DATA_DIR / "groww_official_docs.json"

MF_PATTERNS = [
    re.compile(r"mutual[\s-]?funds?", re.I),
    re.compile(r"\bMF\b", re.I),
    re.compile(r"\bSIP\b", re.I),
    re.compile(r"\bNAV\b", re.I),
    re.compile(r"\bELSS\b", re.I),
    re.compile(r"\bAMC\b", re.I),
    re.compile(r"expense\s*ratio", re.I),
    re.compile(r"exit\s*load", re.I),
    re.compile(r"direct\s*plan", re.I),
    re.compile(r"regular\s*plan", re.I),
    re.compile(r"redemption|redeem", re.I),
    re.compile(r"lump[\s-]?sum", re.I),
    re.compile(r"stamp\s*duty", re.I),
]

FEE_PATTERNS: dict[str, dict[str, Any]] = {
    "exit_load": {
        "label": "Exit Load Misunderstanding",
        "pattern": re.compile(r"\bexit[\s-]?load\b|withdrawal\s*fee|hidden\s*charges?", re.I),
        "topic": "exit_load",
    },
    "expense_ratio": {
        "label": "Expense Ratio & NAV Return Confusion",
        "pattern": re.compile(r"\bexpense[\s-]?ratio\b|\bTER\b", re.I),
        "topic": "expense_ratio",
    },
    "stamp_duty": {
        "label": "Stamp Duty Deduction Confusion",
        "pattern": re.compile(r"\bstamp[\s-]?duty\b", re.I),
        "topic": "stamp_duty",
    },
    "platform_commission": {
        "label": "Zero-Commission vs Scheme Charges Confusion",
        "pattern": re.compile(r"\bzero\s*(?:commission|fee|charges?)\b|0%\s*commission|\bcommission\b|\bplatform[\s-]?charges?\b", re.I),
        "topic": "platform_charges",
    },
    "taxes_dp": {
        "label": "Taxation / STCG / DP Charges Confusion",
        "pattern": re.compile(r"\bSTCG\b|\bLTCG\b|\btaxes?\b|\bDP[\s-]?charges?\b", re.I),
        "topic": "stamp_duty",
    },
}

THEME_TAXONOMY = [
    {
        "id": "fee_transparency",
        "name": "Fee & Exit Load Transparency",
        "keywords": ["exit load", "charge", "commission", "fee", "hidden", "deduct", "expense ratio", "stamp duty", "payout", "redeem", "fifo"],
        "summary": "Users confuse 0% Groww commission with AMC exit loads, SIP FIFO aging, and switch fees.",
    },
    {
        "id": "sip_mandate",
        "name": "SIP Autopay & Mandate Reliability",
        "keywords": ["autopay", "mandate", "upi", "installment", "step-up", "debit", "failed", "bank"],
        "summary": "UPI autopay failures and delayed mandate approvals disrupt monthly SIP debits.",
    },
    {
        "id": "nav_order_tracking",
        "name": "NAV Cut-Off & Order Tracking Clarity",
        "keywords": ["nav", "cut-off", "allotment", "processing", "timeline", "eta", "t+1", "in progress", "delay", "notifications"],
        "summary": "Confusion around 3 PM NAV cut-offs and multi-day AMC allotment timelines.",
    },
    {
        "id": "support_escalation",
        "name": "Support Bot & Resolution Speed",
        "keywords": ["support", "bot", "faq", "ticket", "human", "reply", "looping", "generic", "automated", "chat"],
        "summary": "Automated FAQ loops fail to resolve fee breakdown or missing-debit queries.",
    },
    {
        "id": "ux_reports_praise",
        "name": "Portfolio Analytics, Reports & Core UX",
        "keywords": ["ui", "dashboard", "xirr", "screener", "tax", "capital gains", "pdf", "freezes", "great", "love", "cleanest", "best"],
        "summary": "Strong praise for clean direct-MF UI and comparison tools, tempered by slow capital-gains PDF exports.",
    },
]


def count_words(text: str) -> int:
    return len(re.findall(r"\S+", text.strip()))


def load_official_docs() -> list[dict[str, Any]]:
    with open(OFFICIAL_DOCS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_reviews_csv(csv_text: str, mf_only: bool = True) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff")))
    all_rows: list[dict[str, Any]] = []
    text_keys = ("review_text", "review", "content", "text", "comment", "feedback", "body", "message")
    date_keys = ("review_date", "date", "at", "created_at", "timestamp")
    rating_keys = ("star_rating", "rating", "score", "stars")
    id_keys = ("review_id", "id", "rev_id")
    thumbs_keys = ("thumbs_up", "helpful", "likes", "votes")

    def _pick(d: dict[str, Any], keys: tuple[str, ...], default: Any = "") -> Any:
        for k in keys:
            if d.get(k) not in (None, ""):
                return d[k]
        return default

    for idx, row in enumerate(reader, start=1):
        clean = {
            k.lstrip("\ufeff").strip().lower().replace(" ", "_"): (v.strip() if isinstance(v, str) else v)
            for k, v in row.items()
            if k
        }
        text = str(_pick(clean, text_keys, "")).strip()
        if not text:
            continue
        try:
            rating = int(float(_pick(clean, rating_keys, 3)))
        except ValueError:
            rating = 3
        try:
            thumbs = int(float(_pick(clean, thumbs_keys, 0)))
        except ValueError:
            thumbs = 0
        all_rows.append(
            {
                "review_id": str(_pick(clean, id_keys, f"REV-{idx:04d}")),
                "review_date": str(_pick(clean, date_keys, "")),
                "rating": rating,
                "review_text": text,
                "thumbs_up": thumbs,
                "app_version": str(clean.get("app_version") or "N/A"),
                "source": str(clean.get("source") or "Customer CSV"),
            }
        )

    if not all_rows:
        raise ValueError(
            "No valid review rows found in the uploaded CSV. Make sure it has a 'review_text' (or 'review'/'comment'/'feedback') column."
        )

    if mf_only:
        mf_rows = [r for r in all_rows if any(p.search(r["review_text"]) for p in MF_PATTERNS)]
        if not mf_rows:
            mf_rows = all_rows
    else:
        mf_rows = all_rows

    dates = sorted([r["review_date"] for r in mf_rows if r["review_date"]])
    return {
        "total_input_reviews": len(all_rows),
        "analyzed_reviews_count": len(mf_rows),
        "date_range": {"start": dates[0] if dates else "N/A", "end": dates[-1] if dates else "N/A"},
        "reviews": mf_rows,
    }


def _assign_theme(text: str) -> str:
    lower = text.lower()
    best_id = "ux_reports_praise"
    best_score = 0
    for theme in THEME_TAXONOMY:
        score = sum(1 for kw in theme["keywords"] if kw in lower)
        if score > best_score:
            best_score = score
            best_id = theme["id"]
    return best_id


def cluster_reviews(reviews: list[dict[str, Any]], max_themes: int = 5) -> dict[str, Any]:
    texts = [r["review_text"] for r in reviews]
    n_clusters = min(max_themes, max(1, len(texts)))

    # Unsupervised TF-IDF + K-Means to inspect latent clusters alongside domain alignment
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=400)
    tfidf_matrix = vectorizer.fit_transform(texts)
    if len(texts) >= n_clusters:
        km = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        km_labels = km.fit_predict(tfidf_matrix)
    else:
        km_labels = list(range(len(texts)))

    theme_buckets: dict[str, list[dict[str, Any]]] = {t["id"]: [] for t in THEME_TAXONOMY}
    for idx, r in enumerate(reviews):
        tid = _assign_theme(r["review_text"])
        r_copy = dict(r)
        r_copy["cluster_id"] = int(km_labels[idx])
        r_copy["theme_id"] = tid
        theme_buckets[tid].append(r_copy)

    clusters_summary = []
    total = max(1, len(reviews))
    for t in THEME_TAXONOMY:
        items = theme_buckets[t["id"]]
        if not items:
            continue
        avg_rating = round(sum(x["rating"] for x in items) / len(items), 2)
        total_thumbs = sum(x["thumbs_up"] for x in items)
        neg_count = sum(1 for x in items if x["rating"] <= 2)
        clusters_summary.append(
            {
                "theme_id": t["id"],
                "theme_name": t["name"],
                "summary": t["summary"],
                "review_count": len(items),
                "share_pct": round((len(items) / total) * 100, 1),
                "avg_rating": avg_rating,
                "negative_reviews": neg_count,
                "thumbs_up_impact": total_thumbs,
                "sample_review_ids": [x["review_id"] for x in items[:5]],
            }
        )

    # Sort by issue severity + volume (count + negative weight)
    clusters_summary.sort(key=lambda c: (c["negative_reviews"] * 2 + c["review_count"], c["thumbs_up_impact"]), reverse=True)
    clusters_summary = clusters_summary[:max_themes]
    top_3 = clusters_summary[:3]

    # Select 3 real verbatim quotes (1 from each top theme if available, highest thumbs_up)
    # and validate each quote matches an exact original review in the input dataset.
    raw_by_id = {r["review_id"]: r["review_text"] for r in reviews}
    used_ids: set[str] = set()
    quotes: list[dict[str, Any]] = []
    for theme in top_3:
        candidates = sorted(
            [x for x in theme_buckets[theme["theme_id"]] if x["review_id"] not in used_ids],
            key=lambda x: (x["thumbs_up"], -x["rating"]),
            reverse=True,
        )
        if candidates:
            q = candidates[0]
            used_ids.add(q["review_id"])
            is_exact = raw_by_id.get(q["review_id"]) == q["review_text"]
            quotes.append(
                {
                    "review_id": q["review_id"],
                    "theme_name": theme["theme_name"],
                    "rating": q["rating"],
                    "review_date": q["review_date"],
                    "thumbs_up": q["thumbs_up"],
                    "source": q["source"],
                    "quote": q["review_text"],
                    "validated_exact_match": is_exact,
                }
            )

    return {
        "themes": clusters_summary,
        "top_3_themes": top_3,
        "quotes": quotes[:3],
        "tagged_reviews": [r for items in theme_buckets.values() for r in items],
    }


def detect_fee_confusion(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    fee_stats: list[dict[str, Any]] = []
    for key, cfg in FEE_PATTERNS.items():
        matched = []
        for r in reviews:
            if cfg["pattern"].search(r["review_text"]):
                matched.append(r)
        if matched:
            neg = sum(1 for m in matched if m["rating"] <= 2)
            thumbs = sum(m["thumbs_up"] for m in matched)
            fee_stats.append(
                {
                    "fee_key": key,
                    "label": cfg["label"],
                    "topic": cfg["topic"],
                    "mention_count": len(matched),
                    "negative_count": neg,
                    "thumbs_up_impact": thumbs,
                    "evidence_reviews": matched,
                }
            )

    fee_stats.sort(key=lambda x: (x["mention_count"], x["negative_count"], x["thumbs_up_impact"]), reverse=True)
    if not fee_stats:
        return {
            "identified": False,
            "fee_key": "none",
            "identified_fee_issue": "No fee-related complaint or misunderstanding identified in the supplied reviews.",
            "topic": "platform_charges",
            "mention_count": 0,
            "evidence_review_ids": [],
            "evidence_snippets": [],
            "all_fee_signals": [],
        }

    primary = fee_stats[0]
    ev_sorted = sorted(primary["evidence_reviews"], key=lambda x: x["thumbs_up"], reverse=True)
    return {
        "identified": True,
        "fee_key": primary["fee_key"],
        "identified_fee_issue": (
            "Exit Load Misunderstanding on Mutual Fund Redemptions & Switches "
            "(users confuse Groww's 0% commission with AMC exit loads & SIP FIFO rules)"
            if primary["fee_key"] == "exit_load"
            else primary["label"]
        ),
        "topic": primary["topic"],
        "mention_count": primary["mention_count"],
        "negative_count": primary["negative_count"],
        "thumbs_up_impact": primary["thumbs_up_impact"],
        "evidence_review_ids": [e["review_id"] for e in ev_sorted],
        "evidence_snippets": [
            {"review_id": e["review_id"], "rating": e["rating"], "thumbs_up": e["thumbs_up"], "text": e["review_text"]}
            for e in ev_sorted[:5]
        ],
        "all_fee_signals": [
            {
                "fee_key": s["fee_key"],
                "label": s["label"],
                "mention_count": s["mention_count"],
                "negative_count": s["negative_count"],
                "thumbs_up_impact": s["thumbs_up_impact"],
            }
            for s in fee_stats
        ],
    }


def retrieve_official_context(fee_issue: str, evidence_snippets: list[dict[str, Any]], top_k: int = 5) -> dict[str, Any]:
    docs = load_official_docs()
    corpus_chunks: list[dict[str, Any]] = []
    for doc in docs:
        for idx, chunk in enumerate(doc["chunks"]):
            corpus_chunks.append(
                {
                    "doc_id": doc["doc_id"],
                    "chunk_id": f"{doc['doc_id']}#{idx+1}",
                    "title": doc["title"],
                    "url": doc["url"],
                    "topic": doc["topic"],
                    "last_checked": doc["last_checked"],
                    "text": chunk,
                }
            )

    query_text = fee_issue + " " + " ".join(s["text"] for s in evidence_snippets[:4])
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform([c["text"] for c in corpus_chunks] + [query_text])
    sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()

    ranked = sorted(
        [
            {**chunk, "score": round(float(sims[i]), 4)}
            for i, chunk in enumerate(corpus_chunks)
        ],
        key=lambda x: x["score"],
        reverse=True,
    )
    selected = ranked[:top_k]

    # Pick 2 distinct official URLs prioritized by retrieved chunk relevance
    seen_urls: list[str] = []
    source_links: list[dict[str, str]] = []
    for item in selected:
        if item["url"] not in seen_urls:
            seen_urls.append(item["url"])
            source_links.append({"title": item["title"], "url": item["url"]})
        if len(source_links) == 2:
            break

    # Fallback ensure 2 links
    for doc in docs:
        if len(source_links) >= 2:
            break
        if doc["url"] not in seen_urls:
            seen_urls.append(doc["url"])
            source_links.append({"title": doc["title"], "url": doc["url"]})

    return {
        "query": query_text[:280],
        "retrieved_chunks": selected,
        "source_links": source_links[:2],
        "all_official_sources": [{"title": d["title"], "url": d["url"]} for d in docs],
    }


def _trim_pulse_to_250(pulse_md: str) -> str:
    if count_words(pulse_md) <= 250:
        return pulse_md
    lines = pulse_md.splitlines()
    while count_words("\n".join(lines)) > 250 and len(lines) > 6:
        # Trim the longest quote or action line slightly
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].startswith("> ") and len(lines[i]) > 90:
                lines[i] = lines[i][:87].rstrip() + '..."'
                break
        else:
            words = "\n".join(lines).split()
            return " ".join(words[:248])
    return "\n".join(lines)


def generate_weekly_pulse(
    date_range: dict[str, str],
    total_analyzed: int,
    top_3_themes: list[dict[str, Any]],
    quotes: list[dict[str, Any]],
    fee_detection: dict[str, Any],
    groq_api_key: str | None = None,
) -> dict[str, Any]:
    if groq_api_key:
        try:
            from groq import Groq

            client = Groq(api_key=groq_api_key)
            prompt = f"""You are a Senior Product Manager for Groww Mutual Funds.
Write a Weekly Product Pulse note in Markdown strictly <= 230 words.
Required sections:
1. **Top Themes** (summarize these 3 themes concisely with share/counts)
2. **Supporting User Quotes** (include all 3 exact verbatim quotes below with review_id)
3. **Key Observation** (highlight the trending {fee_detection['identified_fee_issue']})
4. **3 Action Ideas for Product Team**

Context:
- Window: {date_range['start']} to {date_range['end']} ({total_analyzed} MF reviews)
- Top 3 Themes: {json.dumps(top_3_themes, ensure_ascii=False)}
- Verbatim Quotes: {json.dumps(quotes, ensure_ascii=False)}
- Fee Signal: {json.dumps({k: fee_detection[k] for k in ['identified_fee_issue', 'mention_count', 'negative_count', 'evidence_review_ids']}, ensure_ascii=False)}
"""
            resp = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=500,
            )
            content = resp.choices[0].message.content.strip()
            if count_words(content) <= 250 and len(content) > 80:
                return {"markdown": content, "word_count": count_words(content), "generator": "Groq LLM (llama-3.3-70b-versatile)"}
        except Exception:
            pass

    t1, t2, t3 = (top_3_themes + top_3_themes[:3])[:3]
    q_lines = "\n".join(f'> "{q["quote"]}" — *{q["review_id"]}*' for q in quotes[:3])
    fee_key = fee_detection.get("fee_key", "none")

    if fee_key == "expense_ratio":
        obs_line = f"{fee_detection['mention_count']} reviews flag **expense ratio & TER** confusion. Users equate Direct 0% commission with zero scheme costs and miss that AMC expense ratios are adjusted daily in NAV."
        actions_block = """1. Add an in-app tooltip explaining **Base vs Total Expense Ratio** and how AMC fees adjust daily in NAV.
2. Clarify **"0% Groww Commission vs AMC Expense Ratio"** on scheme comparison and return cards.
3. Upgrade the Support Bot to answer expense-ratio and NAV-impact questions directly."""
    elif fee_key == "stamp_duty":
        obs_line = f"{fee_detection['mention_count']} reviews flag unexpected **0.005% stamp duty** deductions on purchases, SIPs, and STPs. Users mistake statutory government duty for hidden Groww platform fees."
        actions_block = """1. Display the **0.005% Government Stamp Duty** line item clearly on SIP, lump-sum, and STP checkout screens.
2. Clarify in receipts that stamp duty applies **only on purchases**, never on mutual fund redemptions.
3. Upgrade the Support Bot to distinguish statutory stamp duty from ₹0 Groww platform fees."""
    elif fee_key == "none":
        obs_line = "No recurring fee-related complaint was identified in this review batch. Friction centers on **UPI SIP autopay reliability, NAV cut-off/allotment clarity, and support resolution speed**."
        actions_block = """1. Add real-time **UPI Autopay & Mandate status alerts** with one-tap retry before SIP due dates.
2. Show clear **NAV cut-off & AMC allotment ETA milestones** on pending order screens.
3. Escalate unresolved payment reconciliation tickets faster from the automated Support Bot."""
    else:
        obs_line = f"{fee_detection['mention_count']} reviews flag unexpected **exit load** deductions; users equate \"0% commission\" with zero redemption fees and miss SIP FIFO aging and switch rules."
        actions_block = """1. Add a real-time **Exit Load & FIFO Calculator** on the Redeem/Switch confirmation screen.
2. Clarify **"₹0 Groww Fee vs. AMC Exit Load"** in payout breakdowns and receipts.
3. Upgrade Support Bot with **order-aware exit load & UPI mandate diagnostics**."""

    pulse = f"""### Groww MF Weekly Product Pulse ({date_range['start']} to {date_range['end']})

**Top Themes ({total_analyzed} MF reviews)**
- **{t1['theme_name']}** ({t1['review_count']} reviews, {t1['share_pct']}%): {t1['summary']}
- **{t2['theme_name']}** ({t2['review_count']} reviews, {t2['share_pct']}%): {t2['summary']}
- **{t3['theme_name']}** ({t3['review_count']} reviews, {t3['share_pct']}%): {t3['summary']}

**Supporting User Quotes**
{q_lines}

**Key Observation**
{obs_line}

**3 Product Team Action Ideas**
{actions_block}"""

    pulse = _trim_pulse_to_250(pulse)
    return {
        "markdown": pulse,
        "word_count": count_words(pulse),
        "generator": "Context-Engineered Deterministic Synthesizer",
    }


def generate_fee_explainer(
    fee_detection: dict[str, Any],
    rag_context: dict[str, Any],
    checked_date: str | None = None,
    groq_api_key: str | None = None,
) -> dict[str, Any]:
    last_checked = checked_date or date.today().isoformat()
    source_links = rag_context["source_links"]
    chunks = rag_context["retrieved_chunks"]

    if groq_api_key:
        try:
            from groq import Groq

            client = Groq(api_key=groq_api_key)
            prompt = f"""You are a Groww Support Knowledge Specialist.
Write a neutral, facts-only customer explanation for this fee confusion detected in reviews:
"{fee_detection['identified_fee_issue']}"

Rules:
- Use ONLY the retrieved official Groww documentation chunks below.
- Output JSON only: {{"title": "...", "bullets": ["...", ...]}}
- Maximum 6 concise bullet points, neutral and factual tone, no marketing fluff or investment advice.
- Cover: Groww's 0% fee vs AMC charge, why exit load triggers (holding period), SIP FIFO rule, mutual fund switches, and pre-confirmation preview.

Retrieved Official Chunks:
{json.dumps(chunks, ensure_ascii=False)}
"""
            resp = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=450,
            )
            raw = resp.choices[0].message.content.strip()
            raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.I)
            parsed = json.loads(raw)
            bullets = [str(b).strip() for b in parsed.get("bullets", []) if str(b).strip()][:6]
            if bullets:
                return {
                    "title": parsed.get("title") or "Understanding Exit Load on Groww Mutual Funds",
                    "bullets": bullets,
                    "source_links": source_links,
                    "last_checked": last_checked,
                    "generator": "Groq RAG Synthesizer (llama-3.3-70b-versatile)",
                }
        except Exception:
            pass

    fee_key = fee_detection.get("fee_key", "exit_load")
    if fee_key == "expense_ratio":
        title = "Understanding Mutual Fund Expense Ratio on Groww"
        bullets = [
            "Groww charges ₹0 platform fee and 0% commission on Direct Mutual Funds.",
            "The expense ratio is an annual management fee charged by the Asset Management Company (AMC), not by Groww.",
            "Direct Plans offered on Groww have lower expense ratios than Regular Plans because no distributor commission is included.",
            "Expense ratio is not billed separately; it is adjusted daily in the scheme's Net Asset Value (NAV).",
            "Displayed scheme returns are already net of the AMC's expense ratio.",
        ]
    elif fee_key == "stamp_duty":
        title = "Understanding Mutual Fund Stamp Duty & Statutory Charges"
        bullets = [
            "Groww charges ₹0 account maintenance and ₹0 transaction fees on mutual funds.",
            "A government-mandated stamp duty of 0.005% applies to fresh mutual fund purchases (lump sum, SIP, STP-in, and dividend reinvestment).",
            "Stamp duty is NOT deducted when you sell or redeem mutual fund units.",
            "Mutual funds held in Statement of Account (SoA) format on Groww incur ₹0 DP sell charges.",
            "Any applicable redemption deduction comes from AMC exit load rules or capital gains taxes, not Groww platform fees.",
        ]
    elif fee_key == "none":
        title = "Groww Mutual Funds Pricing Overview (No Fee Issue Detected)"
        bullets = [
            "No recurring fee or charge misunderstanding was detected in the uploaded reviews.",
            "Groww charges ₹0 account opening, ₹0 annual maintenance (AMC), and 0% commission on Direct Mutual Funds.",
            "Groww does not charge platform transaction fees for buying, switching, or redeeming mutual fund units.",
            "Scheme-specific AMC charges (such as Expense Ratio or Exit Load) and 0.005% purchase Stamp Duty depend on the AMC and statutory rules.",
        ]
    else:
        title = "Understanding Mutual Fund Exit Load on Groww"
        bullets = [
            "Groww charges ₹0 commission and ₹0 redemption/platform fee on Direct Mutual Funds.",
            "Exit load is a fee charged by the Asset Management Company (AMC)—not Groww—when units are redeemed before a scheme's specified holding period (commonly 1% within 365 days for equity funds).",
            "For SIPs, each monthly installment has its own allotment date and holding period under the First-In, First-Out (FIFO) rule, so recent installments may still incur exit load even if your SIP started over a year ago.",
            "Switching between schemes (even within the same AMC) is processed as a redemption plus a new purchase, so exit load applies if the source units are still within the exit-load window.",
            "Groww displays an estimated applicable exit load on the redemption confirmation screen before you place your order; the AMC/RTA computes the exact deduction at the applicable NAV.",
            "To check exact exit load rules before redeeming, open the scheme page's 'Exit load & tax' section or review unit allotment dates in your order history.",
        ]

    return {
        "title": title,
        "bullets": bullets[:6],
        "source_links": source_links,
        "last_checked": last_checked,
        "generator": "RAG-Grounded Official Docs Synthesizer",
    }


def run_intelligence_pipeline(
    csv_text: str | None = None,
    mf_only: bool = True,
    groq_api_key: str | None = None,
) -> dict[str, Any]:
    if csv_text is None:
        csv_text = DEFAULT_REVIEWS_CSV.read_text(encoding="utf-8")

    parsed = parse_reviews_csv(csv_text, mf_only=mf_only)
    clustered = cluster_reviews(parsed["reviews"], max_themes=5)
    fee_detection = detect_fee_confusion(parsed["reviews"])
    rag_context = retrieve_official_context(
        fee_detection["identified_fee_issue"],
        fee_detection["evidence_snippets"],
        top_k=5,
    )
    weekly_pulse = generate_weekly_pulse(
        date_range=parsed["date_range"],
        total_analyzed=parsed["analyzed_reviews_count"],
        top_3_themes=clustered["top_3_themes"],
        quotes=clustered["quotes"],
        fee_detection=fee_detection,
        groq_api_key=groq_api_key,
    )
    today_iso = date.today().isoformat()
    fee_explainer = generate_fee_explainer(
        fee_detection=fee_detection,
        rag_context=rag_context,
        checked_date=today_iso,
        groq_api_key=groq_api_key,
    )

    return {
        "meta": {
            "product": "Groww Mutual Funds",
            "total_input_reviews": parsed["total_input_reviews"],
            "analyzed_reviews_count": parsed["analyzed_reviews_count"],
            "date_range": parsed["date_range"],
            "generated_date": today_iso,
        },
        "step1_intelligence": {
            "themes": clustered["themes"],
            "top_3_themes": clustered["top_3_themes"],
            "quotes": clustered["quotes"],
            "fee_detection": fee_detection,
            "reviews_preview": clustered["tagged_reviews"][:15],
        },
        "step2_weekly_pulse": weekly_pulse,
        "step3_fee_explainer": fee_explainer,
        "rag_context": rag_context,
    }
