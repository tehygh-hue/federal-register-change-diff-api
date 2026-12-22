# RapidAPI Listing — Federal Register Change-Diff Decision API

Copy-paste copy for the RapidAPI Hub listing form. Everything below is English (buyer-facing).

## Listing fields

| Field | Value |
| --- | --- |
| **API Name** | Federal Register Change-Diff Decision API |
| **Title (≤ 50 chars)** | Federal Register Change-Diff Decision API |
| **One-line summary** | Diff U.S. federal rule changes — effective-dates, comment deadlines, delays, corrections — 0–100 urgency score |
| **Category** | Government → Regulatory Data (secondary: Legal, Analytics) |
| **Tags / keywords** | federal register, regulation, rulemaking, compliance, regulatory affairs, effective date, comment deadline, rin, docket, legal, government data, mcp |
| **Base URL** | `https://federal-register-change-diff-api.onrender.com` (replace with your Render URL) |
| **OpenAPI import** | Upload `docs/openapi.json` (RapidAPI → Add API → Import OpenAPI) |
| **Auth** | API Key (RapidAPI managed: `X-RapidAPI-Key` + `X-RapidAPI-Host`) |
| **Proxy secret** | Optional `X-RapidAPI-Proxy-Secret` (set `RAPIDAPI_PROXY_SECRET` on the server and the same value in RapidAPI's Secret Headers) |
| **Health check** | `GET /health` → `{"status":"ok"}` |

## Short description (≤ 160 chars)

Diff U.S. federal rule changes — effective-date & comment-deadline moves, delays, corrections — with day deltas and a 0–100 urgency score.

## Long description (Markdown for the listing page)

**Know in one call what changed in U.S. federal rulemaking — and how urgently it affects you.**

Federal Register Change-Diff Decision API uses the **official, keyless Federal Register API v1** (public-domain U.S.
government data) and turns it into a **decision layer**: rulemaking-family diffs, typed change events, day deltas and
a deterministic **`compliance_urgency_score` (0–100)**. Built for in-house counsel, compliance and regulatory-affairs
teams, GRC tools, Slack bots and AI agents.

- **`GET /v1/changes`** — scan documents published in the last `days` (default 30; RULE + PRORULE), group them into
  **rulemaking families** (RIN → docket → document) and diff `effective_on` / `comments_close_on` against the earlier
  document in the family:
  - **`change_types[]`** — `effective_date_changed`, `comment_deadline_changed`, `delay_notice`, `correction`, `new`, `related_action`
  - **`effective_date_change` / `comment_deadline_change`** — previous, current, `delta_days`, `direction` (`delayed` /
    `accelerated`, `extended` / `shortened`)
  - **`compliance_urgency_score`** + `urgency_band` (`critical` / `high` / `medium` / `low` / `informational`) with an
    auditable `urgency.components` breakdown, `action_required` steps (`ACT_NOW` → `REVIEW_NOW` → `PLAN_ACTION` →
    `MONITOR` → `INFORMATIONAL`), `days_until_effective` / `effective_status`, `days_until_comment_close` /
    `comment_status`, RIN / docket / CFR references, agency names and links
  - Filters: `agency`, `cfr_title`, `cfr_part`, `keyword`, `rin`, `document_type`, `significant_only`,
    `change_type`, `min_urgency`, `since` / `until`, `limit`
  - Families with only one document inside the window are diffed against earlier RIN/docket history (bounded by
    `max_history_lookups`, default 40; disable with `resolve_history=false`)
- **`GET /v1/rin-timeline`** — every document of one RIN (e.g. `3076-AA32`) from oldest to newest, with per-document
  change types and date deltas, `latest_change`, and current effective-date / comment-period status. `docket=` narrows
  an umbrella RIN (e.g. FAA Airworthiness Directives).
- **`GET /v1/deadlines`** — deadline radar for the next `days_ahead` (default 30) days: `effective_deadlines[]` and
  `comment_deadlines[]`, each with `deadline_date`, `days_remaining`, `compliance_urgency_score`, `urgency_band`,
  `urgency` breakdown and `action_required` steps, sorted by urgency.
- **`as_of=YYYY-MM-DD`** pins the reference date used for days-remaining math (default: today in U.S. Eastern Time).

### Requests

| Endpoint | operationId | Key query parameters |
| --- | --- | --- |
| `GET /health` | `health_check` | — |
| `GET /v1/changes` | `federal_register_changes` | `days` (30), `since`, `until`, `rin`, `agency`, `cfr_title`, `cfr_part`, `keyword`, `document_type` (`RULE,PRORULE`), `significant_only`, `change_type`, `min_urgency`, `resolve_history` (true), `max_history_lookups` (40), `max_documents` (500), `limit` (25), `as_of` |
| `GET /v1/rin-timeline` | `rin_change_timeline` | `rin` (required, e.g. `3076-AA32`), `docket`, `limit` (100), `min_urgency`, `as_of` |
| `GET /v1/deadlines` | `regulatory_deadline_radar` | `days_ahead` (30), `lookback_days` (60), `agency`, `cfr_title`, `cfr_part`, `keyword`, `rin`, `document_type` (`RULE,PRORULE`), `significant_only`, `include_effective` (true), `include_comment` (true), `min_urgency`, `limit` (25), `as_of` |

### Scoring model (v1.0, auditable)

```
compliance_urgency_score = min(100, base_event + timing_pressure + scope_boost)

base_event (strongest event wins)
  effective date moved EARLIER (accelerated)  50  |  moved LATER (delayed) 45
  comment deadline SHORTENED 55                    |  EXTENDED 30
  delay_notice 45  (delay / postpone / stay / suspend / withdraw / rescind / vacatur / defer / toll)
  correction 35    (correction_of set, or action/title "…; Correction")
  new 20           (first document in the family timeline)  |  related_action 15

timing_pressure (larger of effective-date / comment-deadline timing)
  effective_on: in effect 20 · 0–7 d 50 · 8–14 d 40 · 15–30 d 28 · 31–60 d 15 · 61–90 d 8 · 90+ d 0
  comments_close_on: 0–3 d 45 · 4–7 d 35 · 8–14 d 22 · 15–30 d 12 · 31–60 d 5 · 60+ d 0

scope_boost (cap 20):  E.O. 12866 significant +15 · final rule (RULE) +5

bands:   critical 85–100 · high 60–84 · medium 40–59 · low 20–39 · informational 0–19
actions: critical ACT_NOW · high REVIEW_NOW · medium PLAN_ACTION · low MONITOR · informational INFORMATIONAL
```

`/v1/deadlines` adds the same timing + scope components to a flat base of 20 points per deadline type.

### What it can and cannot do (be honest with buyers)

- **Informational only — not legal advice.** Verify every item against the linked Federal Register document (`html_url`).
- Dates come straight from the Federal Register API: an effective date can be empty, and a postponement notice can
  still carry the original `effective_on`. Records with conflicting delay language carry `data_warnings` plus the raw
  `dates_text` / `action` so you can check.
- **Families:** RIN → (split by docket when one RIN carries several dockets — umbrella RINs like FAA Airworthiness
  Directives) → primary docket → document. Recurring fishery `Temporary rule` actions stay standalone.
- `/v1/deadlines` comment deadlines are scanned from documents published in the last `lookback_days` and the selected
  `document_type` (default RULE, PRORULE); effective dates use the API's own effective-date filter.
- No login, no API key needed upstream. Independent tool, not affiliated with the U.S. Office of the Federal Register or GPO.

## Endpoints

| Method | Path | operationId | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | `health_check` | Liveness probe |
| GET | `/` | `service_index` | Service metadata + scoring model |
| GET | `/v1/changes` | `federal_register_changes` | Change-diff sweep ranked by urgency |
| GET | `/v1/rin-timeline` | `rin_change_timeline` | One RIN's timeline + diffs |
| GET | `/v1/deadlines` | `regulatory_deadline_radar` | Upcoming effective dates + comment closings |

## Pricing plans (RapidAPI)

| Plan | Price | Quota | Notes |
| --- | --- | --- | --- |
| **Basic (Free)** | $0 / mo | 20 requests / month | Evaluation |
| **Pro** | $19 / mo | 1,000 requests / month | Regulatory teams, weekly sweeps, bots |
| **Ultra** | $49 / mo | 5,000 requests / month | Daily agent polling, GRC automation |

Suggested rate limit: Free 1 req/s, Pro/Ultra 5 req/s.

## Example requests

### 1) 30-day change sweep

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&limit=10" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" -H "X-RapidAPI-Host: federal-register-change-diff-api.p.rapidapi.com"
```

### 2) Only real changes (dates moved / delay / correction)

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&limit=10&change_type=effective_date_changed,comment_deadline_changed,delay_notice,correction" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" -H "X-RapidAPI-Host: federal-register-change-diff-api.p.rapidapi.com"
```

### 3) Agency + keyword + significant only

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&agency=environmental-protection-agency&keyword=ozone&significant_only=true" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" -H "X-RapidAPI-Host: federal-register-change-diff-api.p.rapidapi.com"
```

### 4) RIN timeline

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/rin-timeline?rin=2137-AF45" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" -H "X-RapidAPI-Host: federal-register-change-diff-api.p.rapidapi.com"
```

### 5) Deadline radar

```bash
curl -s "https://federal-register-change-diff-api.onrender.com/v1/deadlines?days_ahead=30&limit=10" \
  -H "X-RapidAPI-Key: $RAPIDAPI_KEY" -H "X-RapidAPI-Host: federal-register-change-diff-api.p.rapidapi.com"
```

## Sample response excerpt (`GET /v1/rin-timeline?rin=3076-AA32`, live capture)

```json
{
  "api_version": "1.0.0",
  "service": "federal-register-change-diff",
  "endpoint": "rin_change_timeline",
  "summary": {
    "rin": "3076-AA32",
    "document_count": 2,
    "upstream_document_count": 2,
    "truncated": false,
    "agencies": ["Federal Mediation and Conciliation Service"],
    "cfr_references": ["29 CFR 1404"],
    "latest_title": "Federal Sector Labor Arbitration; Correction and Extension of Comment Period",
    "latest_document_number": "2026-25981",
    "latest_effective_on": null,
    "latest_comments_close_on": "2027-01-19",
    "change_event_count": 1,
    "change_type_counts": {"effective_date_changed": 0, "comment_deadline_changed": 1, "delay_notice": 0, "correction": 0},
    "highest_urgency_score": 57,
    "latest_effective_status": "unknown",
    "latest_comment_status": "open",
    "days_until_comment_close": 27
  },
  "latest_change": {
    "document_number": "2026-25981",
    "title": "Federal Sector Labor Arbitration; Correction and Extension of Comment Period",
    "type_code": "PRORULE",
    "publication_date": "2026-12-22",
    "comments_close_on": "2027-01-19",
    "days_until_comment_close": 27,
    "family_key": "rin:3076-AA32",
    "change_types": ["related_action", "comment_deadline_changed"],
    "previous_document_number": "2026-24660",
    "comment_deadline_change": {
      "previous": "2027-01-04",
      "current": "2027-01-19",
      "delta_days": 15,
      "direction": "extended",
      "previous_document_number": "2026-24660"
    },
    "compliance_urgency_score": 42,
    "urgency_band": "medium",
    "urgency": {
      "components": {
        "base_event": {"points": 30, "event": "comment_deadline_extended", "reason": "comment deadline EXTENDED 2027-01-04 -> 2027-01-19 (+15 days)"},
        "timing_pressure": {"points": 12, "field": "comments_close_on", "basis": "comment deadline in 27 day(s)"},
        "scope_boost": {"points": 0, "reasons": []},
        "raw_total": 42,
        "capped": false
      }
    },
    "action_required": {
      "code": "PLAN_ACTION",
      "priority": "P2",
      "steps": [
        "Comment deadline EXTENDED from 2027-01-04 to 2027-01-19 (+15 days). Update your comment plan; new deadline 2027-01-19."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/12/22/2026-25981/..."
  },
  "timeline": [
    {"publication_date": "2026-12-04", "document_number": "2026-24660", "change_types": ["new"], "comments_close_on": "2027-01-04", "compliance_urgency_score": 40, "urgency_band": "medium"},
    {"publication_date": "2026-12-22", "document_number": "2026-25981", "change_types": ["related_action", "comment_deadline_changed"], "comments_close_on": "2027-01-19", "compliance_urgency_score": 42, "urgency_band": "medium"}
  ],
  "warnings": [],
  "evidence": {"api_requests": 1, "pages_fetched": 1, "truncated": false, "scoring_model": "v1.0"},
  "disclaimer": "Informational regulatory-change data from the official Federal Register API (public domain). ..."
}
```

Full real responses for every endpoint: `docs/SAMPLE_OUTPUT.md`.

## Error codes

| HTTP | Meaning |
| --- | --- |
| 200 | OK |
| 401 | Missing/invalid `X-RapidAPI-Proxy-Secret` (only when `RAPIDAPI_PROXY_SECRET` is set on the server) |
| 422 | Invalid input: malformed RIN, unknown `document_type` / `change_type`, `since` after `until`, window > 365 days, out-of-range numbers, both deadline lists disabled, or the Federal Register API rejected a condition (HTTP 400) |
| 503 | Federal Register API unavailable (HTTP 5xx/429 after retries) |

## RapidAPI publish checklist

1. Deploy (Render free blueprint `render.yaml` or Docker) → `GET /health` returns `{"status":"ok"}`.
2. RapidAPI Studio → **Add API → Import OpenAPI** → upload `docs/openapi.json` (or paste the deployed `/openapi.json`).
3. Set the base URL to your Render service URL; add `X-RapidAPI-Proxy-Secret` to Secret Headers if you set `RAPIDAPI_PROXY_SECRET` on the server.
4. Create the plans: Basic (Free) 20/mo · Pro $19 1,000/mo · Ultra $49 5,000/mo.
5. Test each endpoint from the RapidAPI console (e.g. `GET /v1/changes?days=7&limit=5`, `GET /v1/rin-timeline?rin=3076-AA32`, `GET /v1/deadlines?days_ahead=14&limit=5`).

## Notes / FAQ

- **Is there an upstream API key?** No — the Federal Register API v1 is official, free and keyless. You pay only for this normalized diff/decision layer.
- **Is the data real-time?** The Federal Register publishes each business day (~05:00 ET). Responses are cached in-process for 5 minutes; use `CACHE_TTL_SECONDS=0` to disable.
- **How big can one call be?** `/v1/changes` scans up to `max_documents=500` documents per call (a 30-day RULE+PRORULE window is ~400) and does up to 40 history lookups. Narrow with `rin`, `agency`, `cfr_title`, `keyword`, `document_type` or a shorter `days`.
- **Reproducibility:** pass `as_of=YYYY-MM-DD` to pin the reference date for days-remaining math.
- **Not affiliated** with the U.S. Office of the Federal Register or GPO.
