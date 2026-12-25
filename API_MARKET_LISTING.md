# API.market Listing: Federal Register Change-Diff Decision API

> Status (2026-12-25): submitted to API.market for re-review after the reviewer's fixes (previous effective date from the `dates` chain, `partially_withdrawn` type). Active plans: **Free** $0 / 50 calls per month (HARD) · **Pro** $19/mo / 1,000 · **Ultra** $49/mo / 5,000. Live health: https://federal-register-change-diff-api.onrender.com/health · Catalog: https://tehygh-hue.github.io/b2b-api-mcp-hub/#federal-register-change-diff

English listing copy for API.market (20% fee, same-day payout, auto-generated MCP endpoint from OpenAPI).

## Listing fields

| Field | Value |
| --- | --- |
| **Name** | Federal Register Change-Diff Decision API |
| **Meta title (60 char max)** | Federal Register API: Rule Changes and Deadlines |
| **Tagline** | Detect effective-date and comment-deadline changes in U.S. federal rules: typed diffs, day deltas, 0-100 urgency score, MCP-ready |
| **Category** | Government / Regulatory Data (secondary: Legal, Data) |
| **Tags (6)** | Federal Register, Regulation, Compliance, Legal, Government Data, AI Agents |
| **OpenAPI spec** | `docs/openapi.json` (OpenAPI 3.1, stable operationIds) |
| **Base URL for listing** | `https://federal-register-change-diff-api.onrender.com` |
| **Health check** | `GET /health` |
| **Auth** | API.market managed key (`x-api-market-key` header for buyers; the gateway forwards requests to the backend) |

## Short description (160 chars max)

Diff U.S. federal rule changes: effective-date and comment-deadline moves, delays, withdrawals, corrections, with day deltas and a 0-100 urgency score.

## Long description (paste into API.market product description)

**One call tells an AI agent or regulatory team what actually changed in U.S. federal rulemaking, and how urgently.**

Federal Register Change-Diff Decision API sits on top of the **official, keyless Federal Register API v1** (public-domain U.S. government data, no login). Instead of returning another search list, it groups documents into **rulemaking families** (RIN, then docket, then document), diffs each document against the earlier document in its family and returns **typed change events, day deltas and a 0-100 `compliance_urgency_score`**.

What you get back:

- **`change_types[]`**: `effective_date_changed`, `comment_deadline_changed`, `delay_notice`, `withdrawn`, `partially_withdrawn`, `correction`, `new` (first document in the family timeline), `related_action` (follow-up in the same family).
  - `effective_date_changed` is reported only when the later document actually changes the earlier effective date (delay, postponement, stay, suspension, acceleration or change of effective date). A correction's or a deadline-extension notice's own effective date is not treated as a change.
  - `withdrawn` means the whole rule will not take effect.
  - `partially_withdrawn` means only some amendatory instructions are withdrawn and the rest of the rule stands. `partial_withdrawal` lists `affected_instructions` (for example ["1", "2", "5"]) and `affected_parts`, and the action steps say not to stop work on the whole rule.
- **`effective_date_change` / `comment_deadline_change`**: previous date, current date, `delta_days`, `direction` (`delayed` / `accelerated`, `extended` / `shortened`) and the source document number.
- **`compliance_urgency_score` (0-100)** and **`urgency_band`** (`critical` 85-100, `high` 60-84, `medium` 40-59, `low` 20-39, `informational` 0-19) with an auditable `urgency.components` breakdown:
  `score = min(100, base_event + timing_pressure + scope_boost)`
  - `base_event`: effective date accelerated 50, delayed 45, comment deadline shortened 55, extended 30, delay notice 45, withdrawn 35, partially withdrawn 30, correction 35, new 20, related action 15 (strongest event wins)
  - `timing_pressure`: days remaining to the effective date (in effect 20, 0-7 d 50, 8-14 d 40, 15-30 d 28, 31-60 d 15, 61-90 d 8, 90+ d 0) or to the comment deadline (0-3 d 45, 4-7 d 35, 8-14 d 22, 15-30 d 12, 31-60 d 5, 60+ d 0). The larger applies.
  - `scope_boost`: E.O. 12866 significant +15, final rule (RULE) +5 (cap 20)
- **`action_required`**: `ACT_NOW`, `REVIEW_NOW`, `PLAN_ACTION`, `MONITOR` or `INFORMATIONAL`, each with concrete steps.
- **`days_until_effective` / `effective_status`** and **`days_until_comment_close` / `comment_status`** on every record.
- **`rin_ids` / `docket_ids` / `cfr_references` / `agencies`** for routing to the right owner, plus `html_url`, `pdf_url`, `citation`, abstract/action excerpt and (when present) `data_warnings`.

Accuracy on delays and withdrawals is the selling point. Real examples from the live API:

- **Delay (2026-26017, DOE)**: `GET /v1/changes?days=60&change_type=effective_date_changed` returns `previous: 2026-12-24`, `current: 2027-06-21`, `delta_days: 179`, `direction: delayed`. The previous date is read from the recited delay chain in the document's `dates` text ("again delayed until December 24, 2026 ... is further delayed until June 21, 2027"), not from the earlier notice's placeholder API `effective_on`.
- **Partial withdrawal (2026-24612, NRC)**: `GET /v1/changes?days=90&change_type=partially_withdrawn` returns `partially_withdrawn` with `partial_withdrawal.affected_instructions: ["1", "2", "5"]` and a step saying only amendatory instructions 1, 2 and 5 are withdrawn while the rest of the rule stands. It is not reported as a full withdrawal.
- **Full withdrawal (2026-25691, EPA)**: `GET /v1/changes?change_type=withdrawn` returns `withdrawn` and the rule is reported as not taking effect.

### Endpoints

| Method | Path | operationId (MCP tool name) | What it does |
| --- | --- | --- | --- |
| GET | `/health` | `health_check` | Liveness probe |
| GET | `/v1/changes` | `federal_register_changes` | Changed / new documents in a publication window, ranked by compliance urgency |
| GET | `/v1/rin-timeline` | `rin_change_timeline` | Full document timeline for one RIN with per-document diffs and deltas |
| GET | `/v1/deadlines` | `regulatory_deadline_radar` | Upcoming effective dates and comment deadlines within N days |

### Quick start (curl)

Buyer calls go through the API.market gateway with your API.market key in the `x-api-market-key` header:

```bash
# 30-day change sweep, top 10 by urgency
curl -s "https://prod.api.market/api/v1/workflowrefugee/federal-register-change-diff/v1/changes?days=30&limit=10" \
  -H "x-api-market-key: $API_MARKET_KEY"

# Only effective-date moves (see 2026-26017: 2026-12-24 -> 2027-06-21, 179 days delayed)
curl -s "https://prod.api.market/api/v1/workflowrefugee/federal-register-change-diff/v1/changes?days=60&change_type=effective_date_changed&limit=10" \
  -H "x-api-market-key: $API_MARKET_KEY"

# Partial withdrawals only (see 2026-24612: amendatory instructions 1, 2 and 5)
curl -s "https://prod.api.market/api/v1/workflowrefugee/federal-register-change-diff/v1/changes?days=90&change_type=partially_withdrawn" \
  -H "x-api-market-key: $API_MARKET_KEY"

# One RIN timeline
curl -s "https://prod.api.market/api/v1/workflowrefugee/federal-register-change-diff/v1/rin-timeline?rin=3076-AA32" \
  -H "x-api-market-key: $API_MARKET_KEY"

# Deadline radar for the next 30 days
curl -s "https://prod.api.market/api/v1/workflowrefugee/federal-register-change-diff/v1/deadlines?days_ahead=30&limit=10" \
  -H "x-api-market-key: $API_MARKET_KEY"
```

### FAQ

**Which dates does the API compare?** It compares `effective_on` and `comments_close_on` inside each rulemaking family. A date change is reported only when the document actually moves that date (delay, postponement, stay, suspension, acceleration, extension or shortening), never for a correction's own effective date.

**How are postponement effective dates handled?** The new date and the previous date are read from the recited delay chain in the `dates` text. Example: 2026-26017 reports previous `2026-12-24`, current `2027-06-21`, `delta_days` 179, direction `delayed`, even though the earlier notice's API `effective_on` is still `2025-05-16`. If no previous date can be parsed, no delta is reported.

**What is the difference between `withdrawn` and `partially_withdrawn`?** `withdrawn` means the whole rule will not take effect. `partially_withdrawn` means only specific amendatory instructions are withdrawn (for example 2026-24612: instructions 1, 2 and 5); the rest of the rule is not withdrawn and the agency confirms the effective date for the remaining provisions.

**How is `compliance_urgency_score` calculated?** `min(100, base_event + timing_pressure + scope_boost)`. Every record includes the auditable `urgency.components` breakdown.

**Do I need a Federal Register API key?** No. The upstream Federal Register API is public and keyless.

**What happens for an unknown RIN or no matches?** HTTP 200 with an empty timeline or changes list.

**Is this legal advice?** No. It is informational regulatory data from the official Federal Register API; always verify against the linked document (`html_url`).

### MCP-ready (AI agents can call and pay per call)

The OpenAPI spec uses stable `operationId`s, complete parameter schemas and rich descriptions, so API.market can auto-generate an MCP endpoint (Streamable HTTP). The operations become these MCP tools:

| MCP tool | Input (query parameters) |
| --- | --- |
| `federal_register_changes` | `{days?, since?, until?, rin?, agency?, cfr_title?, cfr_part?, keyword?, document_type?, significant_only?, change_type?, min_urgency?, resolve_history?, max_history_lookups?, max_documents?, limit?, as_of?}` |
| `rin_change_timeline` | `{rin (required), docket?, limit?, min_urgency?, as_of?}` |
| `regulatory_deadline_radar` | `{days_ahead?, lookback_days?, agency?, cfr_title?, cfr_part?, keyword?, rin?, document_type?, significant_only?, include_effective?, include_comment?, min_urgency?, limit?, as_of?}` |
| `health_check` | none |

Every response is a self-describing JSON envelope: `api_version`, `service`, `endpoint`, `request_id`, `generated_at`, then `query`, `summary`, the result records, `evidence` (api requests, pages, truncation, history lookups) and `disclaimer`. No state is stored between calls and no login is needed. `as_of=YYYY-MM-DD` pins the reference date used for days-remaining math (default: today in U.S. Eastern Time, the Federal Register's timezone).

## Pricing plans (API.market)

| Plan | Price | Quota | Notes |
| --- | --- | --- | --- |
| **Free** | $0 | 50 calls / month (HARD) | Evaluation, single RIN / deadline lookups |
| **Pro** | $19 / mo | 1,000 requests / month | Regulatory-affairs teams, weekly change sweeps, Slack bots |
| **Ultra** | $49 / mo | 5,000 requests / month | Legal/compliance automation, daily agent polling |

Suggested rate limit: Free 1 req/s, Pro/Ultra 5 req/s. Responses are cached in-process for 5 minutes (`CACHE_TTL_SECONDS`), so repeated agent calls over the same window are cheap.

## Example requests (direct deployment without the gateway)

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&limit=10"
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&agency=securities-and-exchange-commission&cfr_title=17&keyword=disclosure&significant_only=true"
curl -s "https://federal-register-change-diff-api.onrender.com/v1/rin-timeline?rin=3076-AA32"
curl -s "https://federal-register-change-diff-api.onrender.com/v1/deadlines?days_ahead=30&limit=10"
```

## Sample response excerpt (`GET /v1/changes`, live capture 2026-12-23, top record)

```json
{
  "api_version": "1.0.0",
  "service": "federal-register-change-diff",
  "endpoint": "federal_register_changes",
  "request_id": "7f3c1c2a9d10",
  "generated_at": "2026-12-22T23:31:40Z",
  "window": {"since": "2026-11-23", "until": "2026-12-23"},
  "summary": {
    "documents_scanned": 417,
    "families": 411,
    "matched_documents": 417,
    "documents_returned": 5,
    "change_type_counts": {
      "new": 376, "related_action": 41, "effective_date_changed": 16,
      "comment_deadline_changed": 12, "delay_notice": 18, "correction": 18
    },
    "urgency_band_counts": {"critical": 3, "high": 83, "medium": 193, "low": 138, "informational": 0},
    "highest_urgency_score": 100,
    "critical_count": 3,
    "high_or_above_count": 86
  },
  "changes": [
    {
      "document_number": "2026-25282",
      "title": "Health Data, Technology, and Interoperability: ONC Deregulatory Actions To Unleash Prosperity; Correction",
      "type": "Rule",
      "type_code": "RULE",
      "publication_date": "2026-12-11",
      "citation": "91 FR 81404",
      "effective_on": "2026-12-28",
      "days_until_effective": 5,
      "effective_status": "effective_soon",
      "comments_close_on": "",
      "days_until_comment_close": null,
      "comment_status": "none",
      "significant": true,
      "agencies": ["Health and Human Services Department", "Office of the Secretary"],
      "rin_ids": ["0955-AA09"],
      "cfr_references": ["45 CFR 170"],
      "family_key": "rin:0955-AA09",
      "change_types": ["related_action", "correction"],
      "previous_document_number": "2026-21943",
      "effective_date_change": null,
      "comment_deadline_change": null,
      "history": {"resolved": true, "lookup": "rin", "lookup_value": "0955-AA09", "upstream_document_count": 3, "truncated": false},
      "data_warnings": [],
      "compliance_urgency_score": 100,
      "urgency_band": "critical",
      "urgency": {
        "compliance_urgency_score": 100,
        "urgency_band": "critical",
        "components": {
          "base_event": {"points": 35, "event": "correction", "reason": "correction document (corrects an earlier document)"},
          "timing_pressure": {"points": 50, "field": "effective_on", "basis": "effective date in 5 day(s)"},
          "scope_boost": {"points": 20, "reasons": ["E.O. 12866 significant", "final rule (binding)"]},
          "raw_total": 105,
          "capped": true
        },
        "reasons": ["correction document (corrects an earlier document)", "effective date in 5 day(s)", "E.O. 12866 significant", "final rule (binding)"]
      },
      "action_required": {
        "code": "ACT_NOW",
        "priority": "P0",
        "urgency_band": "critical",
        "summary": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
        "steps": [
          "Check the correction text against the original document and update any internal summary or policy that relied on it.",
          "Escalate to the legal/compliance owner today and record the decision."
        ]
      },
      "html_url": "https://www.federalregister.gov/documents/2026/12/11/2026-25282/..."
    }
  ],
  "evidence": {
    "sources_checked": ["https://www.federalregister.gov/api/v1/documents.json"],
    "as_of_date": "2026-12-23",
    "api_requests": 45,
    "cache_hits": 0,
    "pages_fetched": 5,
    "upstream_document_count": 417,
    "truncated": false,
    "history_lookups": 40,
    "history_resolved_documents": 35,
    "scoring_model": "v1.0"
  },
  "disclaimer": "Informational regulatory-change data from the official Federal Register API (public domain). Not legal advice — verify against the linked document (html_url). Independent tool, not affiliated with the U.S. Office of the Federal Register or GPO."
}
```

Full real responses for every endpoint: `docs/SAMPLE_OUTPUT.md`.

## Scoring model (v1.0, auditable)

```
compliance_urgency_score = min(100, base_event + timing_pressure + scope_boost)

base_event (strongest event of the document wins)
  effective_date_changed & moved EARLIER (accelerated)   50
  effective_date_changed & moved LATER   (delayed)       45
  delay_notice (delay/postpone/stay/suspend/withdraw/rescind/vacatur/defer/toll)  45
  correction (correction_of set, or action/title "…; Correction")                 35
  comment_deadline_changed & SHORTENED                   55
  comment_deadline_changed & EXTENDED                    30
  new (first document in the rulemaking family timeline) 20
  related_action (follow-up in the same family)          15

timing_pressure (the larger of the effective-date and comment-deadline timing applies)
  effective_on: in effect/passed 20 · 0–7 d 50 · 8–14 d 40 · 15–30 d 28 · 31–60 d 15 · 61–90 d 8 · 90+ d 0
  comments_close_on: 0–3 d 45 · 4–7 d 35 · 8–14 d 22 · 15–30 d 12 · 31–60 d 5 · 60+ d 0

scope_boost (cap 20)
  E.O. 12866 significant (significant=true)  +15
  final rule (type RULE)                      +5

bands:    critical 85–100 · high 60–84 · medium 40–59 · low 20–39 · informational 0–19
actions:  critical ACT_NOW · high REVIEW_NOW · medium PLAN_ACTION · low MONITOR · informational INFORMATIONAL
```

`/v1/deadlines` uses the same timing + scope components with a flat deadline base of 20 points
(`effective_date 2026-12-31 in 8 days` + significant rule = 20 + 40 + 20 = 80 → high).

### What it can and cannot do (be honest with buyers)

- **Informational only — not legal advice.** Always verify against the linked Federal Register document (`html_url`).
- The **Federal Register API** is the single source (official, public domain, no key). Dates are whatever that API
  publishes: an effective date can be empty, or a postponement notice can still carry the original `effective_on`.
  When delay language and an earlier structured `effective_on` conflict, the record carries a `data_warnings` entry and
  the raw `dates_text` / `action` fields so you can verify.
- **Families:** RIN first; a RIN that carries two or more distinct dockets inside the batch (umbrella RINs such as FAA
  Airworthiness Directives, RIN 2120-AA64) is split by docket; otherwise the primary docket; otherwise the document itself.
  Recurring `Temporary rule` fishery actions are kept as standalone documents.
- **History lookups:** families with only one document inside the window are diffed against earlier family history by
  RIN or docket, bounded by `max_history_lookups` (default 40; set `resolve_history=false` or
  `max_history_lookups=0` to skip). Lookup documents are returned in `history`.
- `/v1/deadlines` comment deadlines are scanned locally from documents published in the last `lookback_days`
  (default 60) days and the selected `document_type` (default RULE, PRORULE) because the Federal Register API has no
  comment-close-date filter. Effective dates use the API's own `conditions[effective_date]` filter.
- `/v1/rin-timeline` fetches the newest `limit` documents (max 200); umbrella RINs are flagged in `warnings` and
  diffs are computed per docket family.
- Independent tool. Not affiliated with the U.S. Office of the Federal Register or GPO.

## Error codes

| HTTP | Meaning |
| --- | --- |
| 200 | OK |
| 401 | Missing/invalid `X-RapidAPI-Proxy-Secret` (only when `RAPIDAPI_PROXY_SECRET` is set on the server) |
| 422 | Invalid input: malformed RIN, unknown `document_type` / `change_type` token, `since` after `until`, window > 365 days, out-of-range numbers, both `include_effective` and `include_comment` false, or a query the Federal Register API rejected (HTTP 400) |
| 503 | Federal Register API unavailable (HTTP 5xx/429 after retries) or returned an unusable response |

## API.market publish checklist

1. Deploy the service (Render free — `render.yaml` included — or Docker) and confirm `GET /health` → `{"status":"ok"}`.
2. In API.market dashboard: **Create API → Import from OpenAPI** and upload `docs/openapi.json` (or paste the deployed `/openapi.json`).
3. Set base URL to `https://<service>` and configure auth as API.market requires.
4. Check that API.market auto-generated the MCP endpoint and exposes the 4 tools (`health_check`, `federal_register_changes`, `rin_change_timeline`, `regulatory_deadline_radar`).
5. Create the plans (Free trial $0 · 50 calls / 7 days HARD limit · Pro $19 1,000/mo · Ultra $49 5,000/mo).
6. Test an end-to-end call through the marketplace and through the MCP endpoint.

## Notes

- **Stateless / no retention:** requests are processed in memory only. Federal Register responses are cached in-process
  for 5 minutes (`CACHE_TTL_SECONDS`, 0 disables) to keep page walks and repeated agent calls fast.
- **Render free tier:** sleeps after ~15 min idle; first call can take ~30–60 s to wake.
- **Latency:** `/v1/changes` with the default 30-day window walks ~5 pages and up to 40 history lookups (5 parallel
  workers) — about 3–5 s live, ~0.05 s cached. Smaller windows are much faster. `/v1/rin-timeline` is one page (~0.4 s).
  `/v1/deadlines` walks ~10 pages (~2 s).
- **Pin the reference date** with `as_of=YYYY-MM-DD` to reproduce a past calculation exactly.
- **Not affiliated** with the U.S. Office of the Federal Register or the Government Publishing Office.
