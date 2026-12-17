# Hacker News, StackOverflow & Dev.to Buying-Intent Lead Miner

Mine **Hacker News (stories & live comment threads), StackOverflow, and Dev.to** concurrently for **B2B SaaS buying intent, competitor-churn complaints, and developer tool requests** at **$3.00 per 1,000 leads** — scored `0–100` with enriched author profiles and ready-to-send SDR outreach hooks (**zero headless browser**).

> **Free Tier Calculator**: Apify's **$5.00/mo free Starter credit** mines and scores **1,250 buying-intent & competitor-churn threads/month** across Hacker News, StackOverflow, and DEV.to (the prefilled 1-Click test costs **~$0.02**).

> **Zero-Config 1-Click Test**: Click **Start** with the default keywords (`web scraping alternative`, `MCP server`, `RAG chunking`) to extract live `0–100` scored buying-intent threads, author GitHub/website links, and tailored outreach hooks in seconds.

## Real Output Sample (Dataset Row + Preview Table)

| Score | Tier | Community | Keyword | Discussion / Pain-Point | Buying Triggers | Author | Outreach Hook |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `92` | `HOT_BUYING_INTENT` | `hn_comments` | `web scraping alternative` | Migrating off headless browser scrapers due to RAM cost on 50k Shopify SKUs... | `COMPETITOR_CHURN, ALTERNATIVE_SEARCH` | `dev_ops_k` | Reference their 50k SKU browser RAM bottleneck and offer HTTP JSON extraction |
| `84` | `HIGH_INTENT` | `devto` | `RAG chunking` | Looking for an OpenAPI + Markdown chunker that doesn't split fenced code blocks | `TOOL_RECOMMENDATION_ASK, PAIN_POINT` | `rag_builder` | Share code-fence-safe Markdown + SHA-256 MCP chunking benchmark |

```json
{
  "intentScore": 92,
  "intentTier": "HOT_BUYING_INTENT",
  "platform": "hn_comments",
  "matchedKeyword": "web scraping alternative",
  "titleOrSnippet": "We're migrating off headless browser scrapers because spinning up Chromium for 50k product pages costs 10x more than HTTP JSON endpoints. Any lightweight alternatives?",
  "intentSignals": ["COMPETITOR_CHURN", "ALTERNATIVE_SEARCH", "COST_PAIN_POINT"],
  "authorHandle": "dev_ops_k",
  "authorReputation": 4820,
  "authorPublicLinks": ["https://github.com/dev-ops-k"],
  "engagementCount": 19,
  "postedAtUtc": "2026-12-16T14:22:10Z",
  "outreachHook": "Saw your HN thread on Chromium RAM costs across 50k product pages — lightweight async HTTP extraction cuts compute by ~90% without headless browser overhead.",
  "url": "https://news.ycombinator.com/item?id=42419820"
}
```

## What It Extracts Per Buying-Intent Signal
1. **Multi-Community Commercial Intent Detection**: Scans HN Algolia stories/comments, StackOverflow technical bottleneck threads, and Dev.to engineering posts within your `lookbackDays` window.
2. **0-100 Buying-Intent Scoring & Classification**: Automatically classifies signals into `ALTERNATIVE_SEARCH` (*"looking for an alternative to X"*), `COMPETITOR_CHURN` (*"migrating off X due to pricing/limits"*), `TOOL_RECOMMENDATION_ASK`, or `PAIN_POINT_BOTTLENECK`.
3. **Author B2B Lead Enrichment**: Resolves public author bio, personal/company website, GitHub handle, X/Twitter profile, location, and community reputation/karma.
4. **Tailored SDR Outreach Hook**: Generates a context-specific, non-spammy engineering outreach angle referencing the exact pain point and thread URL.

## Typical Use Cases
- **Competitor-Churn Interception**: Monitor mentions of incumbent SaaS competitors and engage frustrated developers the same day they ask for alternatives.
- **Founder-Led & DevRel Social Selling**: Replace cold email blasts with high-signal responses to engineers actively evaluating tools in your category.
- **Product Discovery & GTM Positioning**: Quantify recurring technical complaints across developer communities to sharpen landing pages and pricing tiers.

## Sample Output
```json
{
  "source": "hn_comments",
  "matchedKeyword": "web scraping alternative",
  "intentTier": "HIGH_BUYING_INTENT",
  "intentCategory": "ALTERNATIVE_SEARCH",
  "intentScore": 86,
  "title": "Ask HN: Best lightweight scraping / Markdown pipeline for RAG in 2026?",
  "url": "https://news.ycombinator.com/item?id=42419820",
  "publishedAt": "2026-12-10T18:22:11Z",
  "snippet": "We are migrating off headless browser scrapers because memory costs exploded. Looking for a pay-per-result Markdown + MCP API...",
  "author": {
    "username": "dev_infra_lead",
    "karmaOrReputation": 4820,
    "website": "https://example-ai-ops.dev",
    "github": "https://github.com/dev-infra-lead",
    "twitter": null
  },
  "outreachHook": "Reference their headless-browser memory cost bottleneck on HN and share a zero-browser pay-per-event Markdown benchmark."
}
```

## Transparent Pay-Per-Event (PPE) Pricing

| Event | Unit Price | Per 1,000 Units | When Charged |
| --- | --- | --- | --- |
| `intent-signal-extracted` | `$0.004` | `$4.00` | Per qualified thread/comment extracted, deduplicated & scored above `minIntentScore` |
| `buyer-lead-enriched` | `$0.004` | `$4.00` | Charged **only** when an author profile is enriched with external bio/website/GitHub/X links & outreach hook |

Platform compute is included, and every run strictly respects your Apify `Maximum cost per run` cap.

## Quick Start: API & MCP Agent Integration

### 1. Call via Python (`apify-client`)
```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_API_TOKEN")
run = client.actor("ponderable_zeitgeist/hn-dev-buying-intent-lead-miner").call(run_input={
    "keywords": ["web scraping alternative", "MCP server", "RAG chunking"],
    "sources": ["hn_stories", "hn_comments", "devto", "stackoverflow"],
    "maxItemsPerKeyword": 5,
    "lookbackDays": 90,
    "minIntentScore": 25,
    "enrichAuthorProfiles": True
})

for lead in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(lead["intentScore"], lead["intentCategory"], lead["url"])
```

### 2. Connect directly to Claude Desktop, Cursor, or Windsurf via Apify MCP
```json
{
  "mcpServers": {
    "b2b-buying-intent-miner": {
      "url": "https://mcp.apify.com/sse?actors=ponderable_zeitgeist/hn-dev-buying-intent-lead-miner",
      "headers": {
        "Authorization": "Bearer YOUR_APIFY_API_TOKEN"
      }
    }
  }
}
```

### 3. CRM & Outbound Automation
Connect directly to Clay, HubSpot, Slack, n8n, Make, or `apify-b2b-rag-mcp-server` (`mine_developer_buying_intent_leads`) on an hourly or daily schedule for real-time buying-intent alerts.

### 1-Command Claude Code CLI Setup
```bash
claude mcp add --transport sse apify-hn-dev-buying-intent-lead-miner "https://mcp.apify.com/sse?actors=ponderable_zeitgeist/hn-dev-buying-intent-lead-miner" --header "Authorization: Bearer YOUR_APIFY_API_TOKEN"
```
