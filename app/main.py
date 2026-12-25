"""Federal Register Change-Diff Decision API — FastAPI entry point.

API.market / RapidAPI / Zyla ready: every business endpoint is a plain JSON GET with
query parameters, and the OpenAPI 3.1 schema is served at /openapi.json (a static copy
lives in docs/openapi.json with stable operationIds that become MCP tool names).
"""

from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterator

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request

from . import API_NAME, __version__
from .diff import (
    CHANGE_TYPES,
    SCORING_MODEL,
    InputError,
    changes_core,
    deadlines_core,
    rin_timeline_core,
)
from .sources import USER_AGENT, SourceClient, SourceError, UpstreamInputError

try:  # the Federal Register publishes on U.S. Eastern Time
    from zoneinfo import ZoneInfo

    _EASTERN: Any = ZoneInfo("America/New_York")
except Exception:  # pragma: no cover - tz database missing
    _EASTERN = timezone(timedelta(hours=-5))

SOURCES = ["federalregister.gov/api/v1/documents.json"]

DESCRIPTION = """
**Detect what actually changed in a U.S. federal rulemaking (effective dates, comment deadlines, delays, withdrawals, corrections) and get one compliance-urgency score an AI agent or regulatory team can act on.**

Federal Register Change-Diff Decision API sits on top of the **official, keyless Federal Register API v1**
(public-domain U.S. government data). Instead of returning another search list, it groups documents into
**rulemaking families** (RIN, then docket, then document), compares each document against the earlier document in
its family and returns **typed change events, day deltas and a 0-100 `compliance_urgency_score`**.

### What you get

- **`change_types[]`**: `effective_date_changed`, `comment_deadline_changed`, `delay_notice`, `withdrawn`,
  `partially_withdrawn`, `correction`, `new` (first document in the family timeline), `related_action` (follow-up
  in the same family).
  - `effective_date_changed` is reported only when the later document actually changes the earlier effective
    date (delay / postponement / stay / suspension / acceleration / change of effective date). A correction's or
    a deadline-extension notice's own effective date is not treated as a change.
  - `withdrawn` means the whole rule will not take effect (action contains "withdrawal").
  - `partially_withdrawn` means only some amendatory instructions are withdrawn and the rest of the rule stands.
    `partial_withdrawal` lists `affected_instructions` (for example `["1", "2", "5"]`) and `affected_parts`,
    and the action steps say not to stop work on the whole rule.
- **`effective_date_change` / `comment_deadline_change`**: previous date, current date, `delta_days`,
  `direction` (`delayed` / `accelerated`, `extended` / `shortened`) and the source document.
- **`compliance_urgency_score` (0-100)** + `urgency_band`
  (`critical` 85-100, `high` 60-84, `medium` 40-59, `low` 20-39, `informational` 0-19) with an auditable
  `urgency.components` breakdown:
  `score = min(100, base_event + timing_pressure + scope_boost)`
  - `base_event`: effective date accelerated 50, delayed 45, comment deadline shortened 55, extended 30,
    delay notice 45, withdrawn 35, partially withdrawn 30, correction 35, new 20, related action 15 (strongest
    event wins). A correction-only document carries no timing pressure (its own effective date is not a
    compliance deadline).
  - `timing_pressure`: days remaining to the effective date (in effect 20, 0-7 d 50, 8-14 d 40, 15-30 d 28,
    31-60 d 15, 61-90 d 8, 90+ d 0) or to the comment deadline (0-3 d 45, 4-7 d 35, 8-14 d 22, 15-30 d 12,
    31-60 d 5, 60+ d 0). The larger applies.
  - `scope_boost`: E.O. 12866 significant +15, final rule (RULE) +5 (cap 20)
- **`action_required`**: `ACT_NOW`, `REVIEW_NOW`, `PLAN_ACTION`, `MONITOR` or `INFORMATIONAL` with concrete steps.
- **`days_until_effective` / `effective_status`** and **`days_until_comment_close` / `comment_status`** on every record.
- **`rin_ids` / `docket_ids` / `cfr_references` / `agencies`** for routing to the right owner, plus `html_url`,
  `pdf_url`, `citation` and an abstract/action excerpt.

### Endpoints

| Method | Path | operationId (MCP tool name) | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | `health_check` | Liveness probe |
| GET | `/` | `service_index` | Service metadata, scoring model, endpoint list |
| GET | `/v1/changes` | `federal_register_changes` | Changed / new documents in a publication window, ranked by compliance urgency |
| GET | `/v1/rin-timeline` | `rin_change_timeline` | Full document timeline for one RIN with per-document diffs and deltas |
| GET | `/v1/deadlines` | `regulatory_deadline_radar` | Upcoming effective dates and comment deadlines within N days |

### Quick start (curl)

```bash
# 30-day change sweep ranked by urgency
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=30&limit=10"

# Only documents that moved an effective date (real example: 2026-26017, previous 2026-12-24, current 2027-06-21, delta_days 179)
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=60&change_type=effective_date_changed&limit=10"

# Partial withdrawal (real example: 2026-24612, amendatory instructions 1, 2 and 5 withdrawn; rest stands)
curl -s "https://federal-register-change-diff-api.onrender.com/v1/changes?days=90&change_type=partially_withdrawn"

# One RIN timeline
curl -s "https://federal-register-change-diff-api.onrender.com/v1/rin-timeline?rin=3076-AA32"

# Upcoming effective dates and comment deadlines
curl -s "https://federal-register-change-diff-api.onrender.com/v1/deadlines?days_ahead=30&limit=10"
```

### How the diff works (stateless)

1. Pull documents from `documents.json` for the requested window (default 30 days, RULE + PRORULE).
2. Group them into **rulemaking families**: the RIN (regulation identifier number); when one RIN carries two or
   more different dockets in the batch (umbrella RINs such as FAA Airworthiness Directives) the family is split
   by docket; otherwise the primary docket; otherwise the document itself.
3. Walk each family chronologically and diff `effective_on` / `comments_close_on` against the previous
   non-empty value, only for documents that actually change that date (see `change_types` above). For
   postponement notices the new effective date is read from the `dates` text ("further delayed until
   December 31, 2027"), not from the API `effective_on` placeholder. The previous effective date is read from
   the delay chain in the current document's `dates` text ("... again delayed until December 24, 2026 ... is
   further delayed until June 21, 2027") or from the earlier document's `dates` text, not from the earlier
   document's placeholder `effective_on`. If neither can be read, no delta is returned and a `data_warnings`
   entry says so. Full withdrawals get `withdrawn`; partial withdrawals get `partially_withdrawn`;
   delay/postponement/stay/suspend/defer/toll language gets `delay_notice`; correction documents
   (`correction_of` set or action/title ending in "Correction") get `correction`.
4. For families with only one document inside the window, `/v1/changes` looks up the earlier history by RIN
   (or docket), bounded by `max_history_lookups` (default 40), so a delay notice published today is still
   diffed against the rule it delays.
5. Score with the deterministic model above and sort by urgency. Records whose structured date conflicts with the
   document wording carry `data_warnings[]` plus the raw `dates_text` / `action`.

### FAQ

**Which dates does the API compare?** It compares `effective_on` and `comments_close_on` inside each
rulemaking family. A date change is reported only when the document actually moves that date (delay,
postponement, stay, suspension, acceleration, extension or shortening), never for a correction's own
effective date.

**How are postponement effective dates handled?** The new date and the previous date are read from the
recited delay chain in the `dates` text. Example: 2026-26017 reports previous `2026-12-24`, current
`2027-06-21`, `delta_days` 179, direction `delayed`, even though the earlier notice's API `effective_on`
is still `2025-05-16`.

**What is the difference between `withdrawn` and `partially_withdrawn`?** `withdrawn` means the whole rule
will not take effect. `partially_withdrawn` means only specific amendatory instructions are withdrawn (for
example 2026-24612: instructions 1, 2 and 5); the rest of the rule is not withdrawn and the agency confirms
the effective date for the remaining provisions.

**How is `compliance_urgency_score` calculated?** `min(100, base_event + timing_pressure + scope_boost)`.
Every record includes the auditable `urgency.components` breakdown.

**Do I need a Federal Register API key?** No. The upstream Federal Register API is public and keyless.

**What happens for an unknown RIN or no matches?** HTTP 200 with an empty timeline or changes list.

**Is this legal advice?** No. It is informational regulatory data from the official Federal Register API;
always verify against the linked document (`html_url`).

### Notes and honest limits

- **Informational only, not legal advice.** Always verify against the linked Federal Register document.
- Dates are whatever the Federal Register API publishes (it can be empty, or a proposed-rule correction can set its
  own effective date). For postponement notices the new date is taken from the `dates` text and flagged in
  `data_warnings`; a missing date is never invented. A RIN with no documents returns 200 with an empty timeline.
- `/v1/deadlines` comment deadlines are scanned locally from documents published in the last `lookback_days`
  (default 60) days and selected document types (default RULE, PRORULE) because the Federal Register API has no
  comment-close-date filter. Effective dates use the API's own `conditions[effective_date]` filter.
- Public-domain U.S. government data from the official Federal Register API; no login, no API key.
  Independent tool, not affiliated with the U.S. Office of the Federal Register or GPO.
"""

from .openapi_examples import RESPONSE_EXAMPLES


app = FastAPI(
    title="Federal Register Change-Diff Decision API",
    version=__version__,
    description=DESCRIPTION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    contact={"name": "Federal Register Change-Diff Decision API"},
    license_info={"name": "Commercial API - API.market listing"},
    servers=[{"url": "/", "description": "Current host (API.market gateway or direct deployment)"}],
    openapi_tags=[
        {"name": "health", "description": "Liveness and service info"},
        {"name": "changes", "description": "Change-diff across recent Federal Register documents (ranked by urgency)"},
        {"name": "rin-timeline", "description": "Timeline and per-document diffs for one RIN (rulemaking family)"},
        {"name": "deadlines", "description": "Upcoming effective dates and comment deadlines"},
    ],
)

def _install_openapi_examples(application: FastAPI) -> None:
    """Attach media-type-level 200 response examples (trimmed real live responses, 2026-12-25)."""
    base_openapi = application.openapi

    def custom_openapi():
        if application.openapi_schema:
            return application.openapi_schema
        schema = base_openapi()
        paths = schema.get("paths", {})
        for key, example in RESPONSE_EXAMPLES.items():
            method, _, path = key.partition(" ")
            operation = (paths.get(path) or {}).get(method.lower())
            if operation is None:
                continue
            responses = operation.setdefault("responses", {})
            content = responses.setdefault("200", {}).setdefault("content", {}).setdefault("application/json", {})
            content.setdefault("example", example)
        return schema

    application.openapi = custom_openapi


_install_openapi_examples(app)



def verify_proxy_secret(request: Request) -> None:
    """Optional RapidAPI gateway check.

    When ``RAPIDAPI_PROXY_SECRET`` is set in the environment, business endpoints require the
    matching ``X-RapidAPI-Proxy-Secret`` header (RapidAPI sends it automatically).
    When the variable is unset the check is disabled. The header is read from the raw
    request so it does not appear as an input parameter in the public OpenAPI schema.
    """
    expected = os.environ.get("RAPIDAPI_PROXY_SECRET")
    if not expected:
        return
    supplied = request.headers.get("X-RapidAPI-Proxy-Secret")
    if not supplied or supplied != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-RapidAPI-Proxy-Secret header.")


def get_source_client() -> Iterator[SourceClient]:
    """FastAPI dependency: an httpx-backed Federal Register client scoped to one request.

    Tests override this dependency with an ``httpx.MockTransport`` client.
    """
    timeout = httpx.Timeout(30.0, connect=10.0)
    with httpx.Client(
        timeout=timeout,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        follow_redirects=True,
    ) as http:
        yield SourceClient(http)


def _envelope(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "api_version": __version__,
        "service": API_NAME,
        "endpoint": endpoint,
        "request_id": uuid.uuid4().hex[:12],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        **payload,
    }


def _handle_errors(fn, *args, **kwargs) -> dict[str, Any]:
    try:
        return fn(*args, **kwargs)
    except (InputError, UpstreamInputError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SourceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _reference_date(as_of: date | None) -> date:
    """Reference date for days-remaining math. Default: today in U.S. Eastern Time."""
    if as_of is not None:
        return as_of
    return datetime.now(_EASTERN).date()


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in value.replace("\n", ",").split(",") if part.strip()]


@app.get(
    "/",
    tags=["health"],
    summary="Service index",
    operation_id="service_index",
    description="Service metadata, version, endpoint list, scoring model and usage notes.",
)
def root() -> dict[str, Any]:
    return {
        "service": API_NAME,
        "name": "Federal Register Change-Diff Decision API",
        "version": __version__,
        "description": (
            "Rulemaking-family diffs on the official Federal Register API: effective-date and comment-deadline "
            "changes, delay/correction notices, day deltas and a compliance_urgency_score (0-100) for AI agents "
            "and regulatory/legal teams."
        ),
        "docs": "/docs",
        "openapi": "/openapi.json",
        "endpoints": [
            "GET /health",
            "GET /v1/changes",
            "GET /v1/rin-timeline",
            "GET /v1/deadlines",
        ],
        "sources": SOURCES,
        "change_types": list(CHANGE_TYPES),
        "scoring": SCORING_MODEL,
        "reference_date_timezone": "America/New_York (override with `as_of`)",
        "disclaimer": (
            "Informational only — not legal advice. Data from the official Federal Register API (public domain). "
            "Independent tool, not affiliated with the U.S. Office of the Federal Register or GPO."
        ),
    }


@app.get(
    "/health",
    tags=["health"],
    summary="Health check",
    operation_id="health_check",
    description="Liveness probe. Returns status, service name, version and the live source list.",
)
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": API_NAME,
        "version": __version__,
        "sources": SOURCES,
    }


@app.get(
    "/v1/changes",
    tags=["changes"],
    summary="Recent Federal Register changes ranked by compliance urgency",
    operation_id="federal_register_changes",
    description=(
        "Scan documents published in a window (default: last 30 days, document types RULE + PRORULE), group them "
        "into rulemaking families (RIN -> docket -> document), diff each document's `effective_on` and "
        "`comments_close_on` against the earlier document in its family, classify change types "
        "(`effective_date_changed`, `comment_deadline_changed`, `delay_notice`, `withdrawn`, `partially_withdrawn`, "
        "`correction`, `new`, `related_action`), compute day deltas and a `compliance_urgency_score` (0-100), and return the records "
        "sorted by urgency. Single-document families are diffed against their RIN/docket history when "
        "`resolve_history` is true (bounded by `max_history_lookups`)."
    ),
    dependencies=[Depends(verify_proxy_secret)],
    response_description=(
        "Summary counts, urgency-ranked change records (change_types, date deltas, compliance_urgency_score, "
        "urgency band/breakdown, action_required) and evidence."
    ),
)
def changes(
    rin: str | None = Query(
        None,
        max_length=20,
        description="Filter to one RIN (regulation identifier number), e.g. `3076-AA32`.",
        examples=["3076-AA32"],
    ),
    agency: str | None = Query(
        None,
        max_length=300,
        description="Agency slug(s), comma-separated — e.g. `transportation-department` or `securities-and-exchange-commission,commodity-futures-trading-commission`.",
    ),
    cfr_title: int | None = Query(None, ge=1, le=50, description="CFR title number filter (e.g. 29 for 29 CFR)."),
    cfr_part: str | None = Query(None, max_length=20, description="CFR part filter (use with `cfr_title`)."),
    keyword: str | None = Query(None, max_length=120, description="Full-text phrase filter (quoted, Federal Register search)."),
    document_type: str = Query(
        "RULE,PRORULE",
        description="Comma-separated Federal Register document types: RULE, PRORULE, NOTICE, PRESDOC or ALL. Default `RULE,PRORULE`.",
    ),
    days: int = Query(30, ge=1, le=365, description="Publication window length in days ending at `until` (default 30). Ignored when `since` is given."),
    since: date | None = Query(None, description="Window start publication date (YYYY-MM-DD). Overrides `days`."),
    until: date | None = Query(None, description="Window end publication date (YYYY-MM-DD). Default: reference date (`as_of` or today ET)."),
    significant_only: bool = Query(False, description="Only E.O. 12866 significant documents."),
    change_type: str | None = Query(
        None,
        description="Comma-separated change-type filter: new, related_action, effective_date_changed, comment_deadline_changed, delay_notice, withdrawn, partially_withdrawn, correction.",
        examples=["effective_date_changed,comment_deadline_changed,delay_notice,withdrawn,correction"],
    ),
    min_urgency: int = Query(0, ge=0, le=100, description="Only return documents with compliance_urgency_score >= this value."),
    resolve_history: bool = Query(
        True,
        description="For families with a single document in the window, look up earlier family history (by RIN or docket) to diff against.",
    ),
    max_history_lookups: int = Query(
        40, ge=0, le=50, description="Maximum upstream history lookups when resolve_history is true (default 40, 0 disables them)."
    ),
    max_documents: int = Query(500, ge=1, le=500, description="Maximum Federal Register documents scanned in the window (default 500)."),
    limit: int = Query(25, ge=1, le=100, description="Maximum change records returned (default 25)."),
    as_of: date | None = Query(None, description="Reference date for days-remaining math (YYYY-MM-DD). Default: today in U.S. Eastern Time."),
    sc: SourceClient = Depends(get_source_client),
) -> dict[str, Any]:
    today = _reference_date(as_of)
    payload = _handle_errors(
        changes_core,
        sc,
        today,
        rin=rin,
        agencies=_split_csv(agency),
        cfr_title=cfr_title,
        cfr_part=cfr_part,
        keyword=keyword,
        document_types=_split_csv(document_type),
        since=since,
        until=until,
        days=days,
        significant_only=significant_only,
        change_type_filter=_split_csv(change_type),
        min_urgency=min_urgency,
        resolve_history=resolve_history,
        max_history_lookups=max_history_lookups,
        max_documents=max_documents,
        limit=limit,
    )
    return _envelope("federal_register_changes", payload)


@app.get(
    "/v1/rin-timeline",
    tags=["rin-timeline"],
    summary="Document timeline and change diffs for one RIN",
    operation_id="rin_change_timeline",
    description=(
        "Return every document published under one RIN (regulation identifier number) in chronological order, "
        "with `change_types`, `effective_date_change` / `comment_deadline_change` (previous, current, delta_days, "
        "direction), `compliance_urgency_score` per document, a `changes[]` list of documents that actually moved a "
        "date (or are delay/correction notices), `latest_change` and a `summary` with the current effective-date "
        "and comment-period status. Pass `docket` to narrow an umbrella RIN (e.g. FAA Airworthiness Directives) "
        "to one rulemaking."
    ),
    dependencies=[Depends(verify_proxy_secret)],
    response_description="RIN summary, latest change, changed documents and the full compact timeline.",
)
def rin_timeline(
    rin: str = Query(
        ...,
        min_length=7,
        max_length=12,
        description="Regulation identifier number (RIN) — 4 digits, hyphen, 2 letters, 2 digits. Example: `3076-AA32`.",
        examples=["3076-AA32"],
    ),
    docket: str | None = Query(
        None,
        max_length=60,
        description="Optional docket ID filter (e.g. `FAA-2026-15302`) to narrow an umbrella RIN to one rulemaking.",
    ),
    limit: int = Query(100, ge=1, le=200, description="Maximum documents fetched (newest first), default 100."),
    min_urgency: int = Query(0, ge=0, le=100, description="Only return `changes[]` records with compliance_urgency_score >= this value."),
    as_of: date | None = Query(None, description="Reference date for days-remaining math (YYYY-MM-DD). Default: today in U.S. Eastern Time."),
    sc: SourceClient = Depends(get_source_client),
) -> dict[str, Any]:
    today = _reference_date(as_of)
    payload = _handle_errors(
        rin_timeline_core,
        sc,
        today,
        rin=rin,
        docket=docket,
        limit=limit,
        min_urgency=min_urgency,
    )
    return _envelope("rin_change_timeline", payload)


@app.get(
    "/v1/deadlines",
    tags=["deadlines"],
    summary="Upcoming effective dates and comment deadlines",
    operation_id="regulatory_deadline_radar",
    description=(
        "Deadline radar for the next `days_ahead` days: `effective_deadlines[]` (documents whose published "
        "`effective_on` falls inside the window — from the Federal Register API's effective-date filter) and "
        "`comment_deadlines[]` (documents with an open comment period closing inside the window — scanned from "
        "documents published in the last `lookback_days` days). Every item carries `deadline_type`, "
        "`deadline_date`, `days_remaining`, `compliance_urgency_score`, `urgency_band`, the auditable `urgency` "
        "breakdown and `action_required` steps, sorted by urgency then by date."
    ),
    dependencies=[Depends(verify_proxy_secret)],
    response_description="Urgency-ranked effective-date and comment-period deadlines with summary counts and evidence.",
)
def deadlines(
    days_ahead: int = Query(30, ge=1, le=180, description="How many days ahead to look for deadlines (default 30)."),
    lookback_days: int = Query(
        60,
        ge=7,
        le=180,
        description="How far back to scan publications for open comment periods (default 60).",
    ),
    agency: str | None = Query(None, max_length=300, description="Agency slug(s), comma-separated."),
    cfr_title: int | None = Query(None, ge=1, le=50, description="CFR title number filter."),
    cfr_part: str | None = Query(None, max_length=20, description="CFR part filter (use with `cfr_title`)."),
    keyword: str | None = Query(None, max_length=120, description="Full-text phrase filter."),
    rin: str | None = Query(None, max_length=20, description="Filter to one RIN (e.g. `3076-AA32`)."),
    document_type: str = Query(
        "RULE,PRORULE",
        description="Comma-separated Federal Register document types: RULE, PRORULE, NOTICE, PRESDOC or ALL. Default `RULE,PRORULE`.",
    ),
    significant_only: bool = Query(False, description="Only E.O. 12866 significant documents."),
    include_effective: bool = Query(True, description="Include effective-date deadlines."),
    include_comment: bool = Query(True, description="Include comment-period deadlines."),
    min_urgency: int = Query(0, ge=0, le=100, description="Only return items with compliance_urgency_score >= this value."),
    limit: int = Query(25, ge=1, le=100, description="Maximum items per deadline list (default 25)."),
    as_of: date | None = Query(None, description="Reference date for days-remaining math (YYYY-MM-DD). Default: today in U.S. Eastern Time."),
    sc: SourceClient = Depends(get_source_client),
) -> dict[str, Any]:
    today = _reference_date(as_of)
    payload = _handle_errors(
        deadlines_core,
        sc,
        today,
        days_ahead=days_ahead,
        lookback_days=lookback_days,
        agencies=_split_csv(agency),
        cfr_title=cfr_title,
        cfr_part=cfr_part,
        keyword=keyword,
        rin=rin,
        document_types=_split_csv(document_type),
        significant_only=significant_only,
        include_effective=include_effective,
        include_comment=include_comment,
        min_urgency=min_urgency,
        limit=limit,
    )
    return _envelope("regulatory_deadline_radar", payload)
