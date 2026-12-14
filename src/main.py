"""
Hacker News, StackOverflow & Dev.to Buying-Intent Lead Miner (hn-dev-buying-intent-lead-miner)
- Zero-browser async Python Actor for AI SDR Agents, SaaS founders, and DevTools GTM workflows.
- Concurrently mines HN Algolia Stories & Comments, Dev.to Articles, and StackOverflow Questions,
  scores commercial buying intent (0-100), enriches public author profiles, and generates outreach hooks.
"""

from __future__ import annotations

import asyncio
import html
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from apify import Actor
from bs4 import BeautifulSoup

from .billing import PPEBillingManager

INTENT_PATTERNS: list[tuple[str, int, re.Pattern[str]]] = [
    ("COMPETITOR_CHURN", 28, re.compile(r"\b(alternative\s+to|switching\s+from|migrating\s+from|moving\s+away\s+from|replaced|drop-in\s+replacement)\b", re.I)),
    ("ACTIVE_TOOL_REQUEST", 26, re.compile(r"\b(looking\s+for|any\s+recommendations|what\s+do\s+you\s+use\s+for|recommend\s+a|best\s+tool\s+for|which\s+tool|is\s+there\s+a\s+service)\b", re.I)),
    ("PRICING_OR_QUOTA_PAIN", 22, re.compile(r"\b(too\s+expensive|overpriced|pricing|rate\s+limit|blocked|captcha|costly|enterprise\s+plan|paywall|quota)\b", re.I)),
    ("RELIABILITY_FRICTION", 18, re.compile(r"\b(pain\s+point|frustrating|broken|flaky|bottleneck|struggling\s+with|nightmare|doesn't\s+scale|timeout|maintenance\s+hell)\b", re.I)),
    ("BUILD_VS_BUY_EVAL", 16, re.compile(r"\b(open[-\s]source|self[-\s]hosted|saas|production|benchmark|comparison|vs\.?|api|sdk|workflow|automate)\b", re.I)),
]

URL_EXTRACT_RE = re.compile(r'https?://[^\s<>"\')\]]+', re.I)
HANDLE_RE = re.compile(r"(?:github\.com/|twitter\.com/|x\.com/|linkedin\.com/in/)([A-Za-z0-9_\-]+)", re.I)


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    unesc = html.unescape(raw)
    if "<" not in unesc:
        return re.sub(r"\s+", " ", unesc).strip()
    txt = BeautifulSoup(unesc, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", txt).strip()


def score_buying_intent(text: str, keyword: str, engagement: int, age_days: float) -> tuple[int, str, list[str]]:
    signals: list[str] = []
    score = 18
    low_txt = text.lower()
    kw_tokens = [t for t in re.split(r"\W+", keyword.lower()) if len(t) >= 2]
    matched_tokens = sum(1 for t in kw_tokens if t in low_txt)
    if kw_tokens:
        score += int(round(16 * (matched_tokens / len(kw_tokens))))

    for label, weight, pat in INTENT_PATTERNS:
        if pat.search(text):
            signals.append(label)
            score += weight

    if "?" in text:
        signals.append("DIRECT_QUESTION")
        score += 8
    if engagement >= 20:
        score += 10
    elif engagement >= 5:
        score += 5
    if age_days <= 14:
        score += 8
    elif age_days <= 45:
        score += 4

    score = max(0, min(100, score))
    if "COMPETITOR_CHURN" in signals or score >= 72:
        tier = "HIGH_BUYING_INTENT"
    elif "ACTIVE_TOOL_REQUEST" in signals or "PRICING_OR_QUOTA_PAIN" in signals or score >= 50:
        tier = "ACTIVE_EVALUATION"
    elif score >= 32:
        tier = "PAIN_POINT_DISCOVERY"
    else:
        tier = "ECOSYSTEM_DISCUSSION"
    return score, tier, signals or ["KEYWORD_MATCH"]


def build_outreach_hook(platform: str, author: str, keyword: str, signals: list[str], snippet: str) -> str:
    short = snippet[:110].rstrip(" .,;") + ("..." if len(snippet) > 110 else "")
    if "COMPETITOR_CHURN" in signals:
        return f"Reference @{author}'s {platform} note on switching/alternatives around '{keyword}' ({short}) and offer a zero-lock-in benchmark."
    if "ACTIVE_TOOL_REQUEST" in signals or "DIRECT_QUESTION" in signals:
        return f"Answer @{author}'s {platform} question on '{keyword}' directly with a working snippet/template before pitching."
    if "PRICING_OR_QUOTA_PAIN" in signals:
        return f"Lead with transparent pay-per-event unit economics addressing @{author}'s quota/cost friction around '{keyword}'."
    return f"Share a concise architecture benchmark tailored to @{author}'s {platform} thread on '{keyword}'."


async def enrich_hn_author(client: httpx.AsyncClient, username: str, cache: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if not username or username in ("anonymous", "deleted"):
        return {"reputation": 0, "bio": "", "links": []}
    if username in cache:
        return cache[username]
    info: dict[str, Any] = {"reputation": 0, "bio": "", "links": [f"https://news.ycombinator.com/user?id={username}"]}
    try:
        r = await client.get(f"https://hn.algolia.com/api/v1/users/{username}", timeout=8.0)
        if r.status_code == 200:
            d = r.json()
            about = strip_html(d.get("about") or "")
            urls = URL_EXTRACT_RE.findall(about)
            handles = [f"https://{m.group(0)}" for m in re.finditer(r"(?:github\.com|x\.com|twitter\.com|linkedin\.com/in)/[A-Za-z0-9_\-]+", about, re.I)]
            dedup_links = list(dict.fromkeys([*info["links"], *urls[:4], *handles[:3]]))
            info = {
                "reputation": int(d.get("karma") or 0),
                "bio": about[:280],
                "links": dedup_links,
            }
    except Exception:
        pass
    cache[username] = info
    return info


async def fetch_hn_source(
    client: httpx.AsyncClient, keyword: str, tag: str, max_items: int, min_ts: int
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        r = await client.get(
            "https://hn.algolia.com/api/v1/search",
            params={
                "query": keyword,
                "tags": tag,
                "numericFilters": f"created_at_i>{min_ts}",
                "hitsPerPage": max_items,
            },
            timeout=12.0,
        )
        if r.status_code == 200:
            for h in r.json().get("hits", [])[:max_items]:
                oid = str(h.get("objectID") or "")
                title = strip_html(h.get("title") or h.get("story_title") or "")
                body = strip_html(h.get("comment_text") or h.get("story_text") or h.get("url") or "")
                combined = f"{title} — {body}".strip(" —")
                created_i = int(h.get("created_at_i") or min_ts)
                pts = int(h.get("points") or 0) + int(h.get("num_comments") or 0)
                out.append({
                    "uid": f"hn_{tag}_{oid}",
                    "platform": "HackerNews-Comment" if tag == "comment" else "HackerNews-Story",
                    "keyword": keyword,
                    "title": title[:160] or body[:120],
                    "text": combined[:900],
                    "author": h.get("author") or "anonymous",
                    "url": f"https://news.ycombinator.com/item?id={oid}",
                    "externalUrl": h.get("url") or "",
                    "engagement": pts,
                    "createdTs": created_i,
                    "postedAtUtc": datetime.fromtimestamp(created_i, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                })
    except Exception as exc:
        Actor.log.warning(f"HN ({tag}) query warning for '{keyword}': {exc}")
    return out


async def fetch_devto_source(
    client: httpx.AsyncClient, keyword: str, max_items: int, min_ts: int
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    tag_guess = re.sub(r"[^a-z0-9]", "", keyword.lower().split()[0]) if keyword.strip() else "ai"
    try:
        r = await client.get(
            "https://dev.to/api/articles",
            params={"per_page": max(12, max_items * 3), "tag": tag_guess},
            timeout=12.0,
        )
        items = r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
        if not items:
            r2 = await client.get("https://dev.to/api/articles", params={"per_page": 20, "top": 30}, timeout=12.0)
            items = r2.json() if r2.status_code == 200 and isinstance(r2.json(), list) else []
        kw_tokens = [t for t in re.split(r"\W+", keyword.lower()) if len(t) >= 2]
        for art in items:
            title = art.get("title") or ""
            desc = art.get("description") or ""
            tags = " ".join(art.get("tag_list") or []) if isinstance(art.get("tag_list"), list) else str(art.get("tags") or "")
            blob = f"{title} — {desc} [{tags}]"
            if kw_tokens and not any(t in blob.lower() for t in kw_tokens) and len(out) >= max_items:
                continue
            pub_str = art.get("published_timestamp") or art.get("published_at") or ""
            try:
                dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
                ts_i = int(dt.timestamp())
            except Exception:
                ts_i = min_ts + 86400
            if ts_i < min_ts:
                continue
            usr = art.get("user") or {}
            links = [f"https://dev.to/{usr.get('username')}"] if usr.get("username") else []
            if usr.get("website_url"):
                links.append(usr["website_url"])
            if usr.get("github_username"):
                links.append(f"https://github.com/{usr['github_username']}")
            if usr.get("twitter_username"):
                links.append(f"https://x.com/{usr['twitter_username']}")
            out.append({
                "uid": f"devto_{art.get('id')}",
                "platform": "Dev.to",
                "keyword": keyword,
                "title": title[:160],
                "text": blob[:900],
                "author": usr.get("username") or usr.get("name") or "devto_author",
                "url": art.get("url") or "",
                "externalUrl": usr.get("website_url") or "",
                "engagement": int(art.get("public_reactions_count") or 0) + int(art.get("comments_count") or 0),
                "createdTs": ts_i,
                "postedAtUtc": datetime.fromtimestamp(ts_i, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "preEnriched": {"reputation": int(art.get("public_reactions_count") or 0) * 5, "bio": "", "links": links},
            })
            if len(out) >= max_items:
                break
    except Exception as exc:
        Actor.log.warning(f"Dev.to query warning for '{keyword}': {exc}")
    return out


async def fetch_stackoverflow_source(
    client: httpx.AsyncClient, keyword: str, max_items: int, min_ts: int
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        r = await client.get(
            "https://api.stackexchange.com/2.3/search/advanced",
            params={
                "order": "desc",
                "sort": "relevance",
                "q": keyword,
                "fromdate": min_ts,
                "pagesize": max_items,
                "site": "stackoverflow",
            },
            timeout=12.0,
        )
        if r.status_code == 200:
            for q in r.json().get("items", [])[:max_items]:
                qid = q.get("question_id")
                title = strip_html(q.get("title") or "")
                tags = ", ".join(q.get("tags") or [])
                owner = q.get("owner") or {}
                ts_i = int(q.get("creation_date") or min_ts)
                links = [owner["link"]] if owner.get("link") else []
                out.append({
                    "uid": f"so_{qid}",
                    "platform": "StackOverflow",
                    "keyword": keyword,
                    "title": title[:160],
                    "text": f"{title} [Tags: {tags}]",
                    "author": strip_html(owner.get("display_name") or "so_user"),
                    "url": q.get("link") or f"https://stackoverflow.com/q/{qid}",
                    "externalUrl": "",
                    "engagement": int(q.get("score") or 0) + int(q.get("answer_count") or 0) + int(q.get("view_count", 0) // 100),
                    "createdTs": ts_i,
                    "postedAtUtc": datetime.fromtimestamp(ts_i, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "preEnriched": {"reputation": int(owner.get("reputation") or 0), "bio": "", "links": links},
                })
    except Exception as exc:
        Actor.log.warning(f"StackOverflow query warning for '{keyword}': {exc}")
    return out


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        keywords: list[str] = [k.strip() for k in (inp.get("keywords") or ["web scraping alternative", "MCP server", "RAG chunking"]) if k and str(k).strip()]
        sources: set[str] = {str(s).strip().lower() for s in (inp.get("sources") or ["hn_stories", "hn_comments", "devto", "stackoverflow"])}
        max_per_kw = max(1, min(50, int(inp.get("maxItemsPerKeyword", 5))))
        lookback_days = max(1, min(730, int(inp.get("lookbackDays", 90))))
        min_score = max(0, min(95, int(inp.get("minIntentScore", 20))))
        enrich_authors = bool(inp.get("enrichAuthorProfiles", True))

        billing = PPEBillingManager("hn-dev-buying-intent-lead-miner")
        now_utc = datetime.now(timezone.utc)
        min_ts = int((now_utc - timedelta(days=lookback_days)).timestamp())

        proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or None
        headers = {"User-Agent": "Apify-BuyingIntent-LeadMiner/1.0 (+https://apify.com)"}

        async with httpx.AsyncClient(headers=headers, follow_redirects=True, proxy=proxy_url) as client:
            tasks = []
            for kw in keywords:
                if "hn_stories" in sources:
                    tasks.append(fetch_hn_source(client, kw, "story", max_per_kw, min_ts))
                if "hn_comments" in sources:
                    tasks.append(fetch_hn_source(client, kw, "comment", max_per_kw, min_ts))
                if "devto" in sources:
                    tasks.append(fetch_devto_source(client, kw, max_per_kw, min_ts))
                if "stackoverflow" in sources:
                    tasks.append(fetch_stackoverflow_source(client, kw, max_per_kw, min_ts))

            batches = await asyncio.gather(*tasks)
            raw_candidates: list[dict[str, Any]] = []
            seen_uids: set[str] = set()
            for b in batches:
                for item in b:
                    if item["uid"] not in seen_uids:
                        seen_uids.add(item["uid"])
                        raw_candidates.append(item)

            scored_items: list[dict[str, Any]] = []
            for cand in raw_candidates:
                age_days = max(0.0, (now_utc.timestamp() - cand["createdTs"]) / 86400.0)
                sc, tier, sigs = score_buying_intent(cand["text"], cand["keyword"], cand["engagement"], age_days)
                if sc >= min_score:
                    cand["intentScore"] = sc
                    cand["intentTier"] = tier
                    cand["intentSignals"] = sigs
                    scored_items.append(cand)

            scored_items.sort(key=lambda x: (x["intentScore"], x["engagement"]), reverse=True)

            hn_cache: dict[str, dict[str, Any]] = {}
            if enrich_authors:
                unique_hn_authors = list({
                    r["author"] for r in scored_items
                    if r["platform"].startswith("HackerNews") and r["author"] not in ("anonymous", "deleted")
                })
                await asyncio.gather(*(enrich_hn_author(client, u, hn_cache) for u in unique_hn_authors))

            final_records: list[dict[str, Any]] = []

            for rec in scored_items:
                ok_sig = await billing.charge_event("intent-signal-extracted", 1, idempotency_key=f"sig_{rec['uid']}")
                if not ok_sig:
                    break

                author_info = rec.get("preEnriched") or {"reputation": 0, "bio": "", "links": []}
                if enrich_authors and rec["platform"].startswith("HackerNews"):
                    author_info = hn_cache.get(rec["author"], author_info)

                has_rich_lead = bool(author_info.get("links") or author_info.get("bio") or author_info.get("reputation", 0) >= 100)
                if enrich_authors and has_rich_lead:
                    await billing.charge_event("buyer-lead-enriched", 1, idempotency_key=f"lead_{rec['uid']}")

                hook = build_outreach_hook(rec["platform"], rec["author"], rec["keyword"], rec["intentSignals"], rec["text"])
                md_card = (
                    f"### [{rec['intentTier']} · {rec['intentScore']}/100] {rec['title']}\n"
                    f"- **Community**: {rec['platform']} | **Author**: `@{rec['author']}` (Rep: {author_info.get('reputation', 0)}) | **Posted**: {rec['postedAtUtc']}\n"
                    f"- **Triggers**: {', '.join(rec['intentSignals'])} | **URL**: {rec['url']}\n"
                    f"- **Snippet**: {rec['text'][:360]}\n"
                    f"- **SDR Hook**: {hook}"
                )

                dataset_row = {
                    "intentScore": rec["intentScore"],
                    "intentTier": rec["intentTier"],
                    "platform": rec["platform"],
                    "matchedKeyword": rec["keyword"],
                    "titleOrSnippet": rec["title"],
                    "fullExcerpt": rec["text"],
                    "intentSignals": rec["intentSignals"],
                    "authorHandle": rec["author"],
                    "authorReputation": author_info.get("reputation", 0),
                    "authorBio": author_info.get("bio", ""),
                    "authorPublicLinks": author_info.get("links", []),
                    "engagementCount": rec["engagement"],
                    "postedAtUtc": rec["postedAtUtc"],
                    "url": rec["url"],
                    "externalUrl": rec["externalUrl"],
                    "outreachHook": hook,
                    "ragMarkdownCard": md_card,
                }
                final_records.append(dataset_row)

            if final_records:
                await Actor.push_data(final_records)

            tier_counts: dict[str, int] = {}
            for r in final_records:
                tier_counts[r["intentTier"]] = tier_counts.get(r["intentTier"], 0) + 1

            report_lines = [
                "# B2B Buying-Intent, Competitor-Churn & Pain-Point Lead Report",
                f"- **Generated (UTC)**: {now_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                f"- **Keywords Scanned**: {', '.join(keywords)}",
                f"- **Qualified Signals Extracted**: {len(final_records)} (Min Score: {min_score})",
                f"- **Intent Tier Breakdown**: {tier_counts}",
                "",
                "## Top High-Intent Buyer Leads & Outreach Hooks",
                "",
            ]
            for r in final_records[:20]:
                report_lines.append(r["ragMarkdownCard"])
                report_lines.append("")

            await Actor.set_value("INTENT_INTELLIGENCE_REPORT.md", "\n".join(report_lines), content_type="text/markdown; charset=utf-8")
            billing_summary = await billing.flush_telemetry("BILLING_TELEMETRY.json")
            await Actor.set_value("INTENT_SUMMARY.json", {
                "generatedAtUtc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "keywords": keywords,
                "totalQualifiedSignals": len(final_records),
                "tierBreakdown": tier_counts,
                "topLeads": final_records[:15],
                "billing": billing_summary,
            })
            Actor.log.info(f"Extracted {len(final_records)} buying-intent leads across {len(keywords)} keywords.")
