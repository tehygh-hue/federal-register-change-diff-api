"""Regenerate docs/openapi.json and docs/SAMPLE_OUTPUT.md from the live app.

Usage (from the project root):
    python3 scripts/build_docs.py

1. Dumps the FastAPI OpenAPI 3.1 schema to docs/openapi.json (static copy shared by
   API.market / RapidAPI / Zyla; operationIds become MCP tool names).
2. Runs the full pytest suite (mocked + live smoke) and records the summary line.
3. Captures real request/response pairs for every endpoint (live federalregister.gov
   API calls) into docs/SAMPLE_OUTPUT.md.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.sources import clear_cache  # noqa: E402

DOCS = ROOT / "docs"
AS_OF = "2026-12-23"


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def _run_pytest() -> str:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    summary = lines[-1] if lines else "(no pytest output)"
    if proc.returncode != 0:
        print(out)
        raise SystemExit(f"pytest failed with exit code {proc.returncode}")
    return summary


def _get(client: TestClient, path: str, params: dict | None = None) -> dict:
    r = client.get(path, params=params or {})
    if r.status_code != 200:
        raise SystemExit(f"live call failed: GET {path} -> {r.status_code} {r.text[:300]}")
    return r.json()


def _without(d: dict, *keys: str) -> dict:
    return {k: v for k, v in d.items() if k not in keys}


def _compact_change(rec: dict) -> dict:
    """Trim a change record for the markdown sample (keep decision fields)."""
    keep = [
        "document_number",
        "title",
        "type",
        "publication_date",
        "citation",
        "effective_on",
        "days_until_effective",
        "effective_status",
        "comments_close_on",
        "days_until_comment_close",
        "comment_status",
        "significant",
        "agencies",
        "docket_ids",
        "rin_ids",
        "cfr_references",
        "family_key",
        "family_basis",
        "change_types",
        "previous_document_number",
        "effective_date_change",
        "comment_deadline_change",
        "delay_signal_terms",
        "is_correction",
        "correction_of",
        "history",
        "data_warnings",
        "compliance_urgency_score",
        "urgency_band",
        "urgency",
        "action_required",
        "html_url",
    ]
    return {k: rec.get(k) for k in keep if k in rec}


def _table(rows: list[dict], header: list[str], keys: list[str]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    for r in rows:
        cells = []
        for k in keys:
            v = r.get(k)
            if isinstance(v, list):
                v = ", ".join(str(x) for x in v)
            cells.append(str(v if v is not None else "—").replace("|", "\\|")[:120])
        out.append("| " + " | ".join(cells) + " |")
    return out


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    clear_cache()
    client = TestClient(app)

    # ---- static OpenAPI (for API.market / RapidAPI / Zyla import)
    spec = client.get("/openapi.json").json()
    (DOCS / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ---- full pytest (mocked + live)
    pytest_summary = _run_pytest()

    # ---- live request/response pairs
    health = client.get("/health").json()

    changes = _get(client, "/v1/changes", {"days": 30, "limit": 5, "as_of": AS_OF})
    changed_only = _get(
        client,
        "/v1/changes",
        {
            "days": 30,
            "change_type": "effective_date_changed,comment_deadline_changed,delay_notice,correction",
            "limit": 5,
            "as_of": AS_OF,
        },
    )
    timeline_3076 = _get(client, "/v1/rin-timeline", {"rin": "3076-AA32", "as_of": AS_OF})
    timeline_2137 = _get(client, "/v1/rin-timeline", {"rin": "2137-AF45", "as_of": AS_OF})
    timeline_3150 = _get(client, "/v1/rin-timeline", {"rin": "3150-AL43", "as_of": AS_OF})
    deadlines = _get(client, "/v1/deadlines", {"days_ahead": 30, "limit": 5, "as_of": AS_OF})

    err_rin = client.get("/v1/rin-timeline", params={"rin": "3076-AA3", "as_of": AS_OF}).json()
    err_type = client.get("/v1/changes", params={"document_type": "COMMENT", "as_of": AS_OF}).json()
    err_since = client.get("/v1/changes", params={"since": "2026-12-20", "until": "2026-12-01", "as_of": AS_OF}).json()
    err_days = client.get("/v1/deadlines", params={"days_ahead": 0, "as_of": AS_OF}).json()

    md: list[str] = []
    md.append("# SAMPLE_OUTPUT — Federal Register Change-Diff Decision API")
    md.append("")
    md.append(f"- Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    md.append(f"- API version: **{health['version']}** · service: `{health['service']}`")
    md.append(f"- Reference date (`as_of`): **{AS_OF}** (U.S. Eastern Time is the default; `as_of` overrides it)")
    md.append(f"- pytest result (mock + live): `{pytest_summary}`")
    md.append("")
    md.append(
        "All responses below were produced live: FastAPI `TestClient` → real federalregister.gov API v1 "
        "(captured 2026-12-23 UTC, no API keys). The Federal Register publishes new documents every business day, "
        "so counts, documents and scores will differ when you re-run; the scoring formula and response shape do not."
    )
    md.append("")

    md.append("## 1. GET /health")
    md.append("")
    md.append("```json")
    md.append(_j(health))
    md.append("```")
    md.append("")

    md.append("## 2. GET /v1/changes?days=30&limit=5 — highest-urgency documents in the last 30 days")
    md.append("")
    md.append("```bash")
    md.append('curl -s "$BASE_URL/v1/changes?days=30&limit=5"')
    md.append("```")
    md.append("")
    md.append("Summary and evidence:")
    md.append("")
    md.append("```json")
    md.append(_j({"summary": changes["summary"], "window": changes["window"], "evidence": changes["evidence"]}))
    md.append("```")
    md.append("")
    md.append("Top 5 records (compact — decision fields only; the API returns the full record):")
    md.append("")
    md.append("```json")
    md.append(_j([_compact_change(r) for r in changes["changes"]]))
    md.append("```")
    md.append("")
    md.append("Urgency table for the same response:")
    md.append("")
    md.extend(
        _table(
            changes["changes"],
            ["score", "band", "doc", "type", "change_types", "effective_on", "comments_close_on", "title"],
            ["compliance_urgency_score", "urgency_band", "document_number", "type_code", "change_types", "effective_on", "comments_close_on", "title"],
        )
    )
    md.append("")

    md.append("## 3. GET /v1/changes with `change_type=effective_date_changed,comment_deadline_changed,delay_notice,correction`")
    md.append("")
    md.append("Only documents that actually moved a date, or are delay/correction notices:")
    md.append("")
    md.append("```bash")
    md.append(
        'curl -s "$BASE_URL/v1/changes?days=30&limit=5&change_type=effective_date_changed,comment_deadline_changed,delay_notice,correction"'
    )
    md.append("```")
    md.append("")
    md.append("```json")
    md.append(_j({"summary": changed_only["summary"]}))
    md.append("```")
    md.append("")
    md.extend(
        _table(
            changed_only["changes"],
            ["score", "band", "doc", "type", "change_types", "delta", "title"],
            ["compliance_urgency_score", "urgency_band", "document_number", "type_code", "change_types", "comment_deadline_change", "title"],
        )
    )
    md.append("")
    md.append("Full record of the top change:")
    md.append("")
    md.append("```json")
    md.append(_j(_compact_change(changed_only["changes"][0])))
    md.append("```")
    md.append("")

    for idx, (title, body) in enumerate(
        [
            ("4. GET /v1/rin-timeline?rin=3076-AA32 — comment period extended (+15 days)", timeline_3076),
            ("5. GET /v1/rin-timeline?rin=2137-AF45 — comment deadline moved 2027-01-04 → 2027-01-19", timeline_2137),
            ("6. GET /v1/rin-timeline?rin=3150-AL43 — effective date moved EARLIER (correction)", timeline_3150),
        ]
    ):
        md.append(f"## {title}")
        md.append("")
        md.append("```bash")
        md.append(f'curl -s "$BASE_URL/v1/rin-timeline?rin={body["summary"]["rin"]}"')
        md.append("```")
        md.append("")
        md.append("Summary:")
        md.append("")
        md.append("```json")
        md.append(_j(body["summary"]))
        md.append("```")
        md.append("")
        md.append("Timeline:")
        md.append("")
        md.append("```json")
        md.append(_j(body["timeline"]))
        md.append("```")
        md.append("")
        md.append("`latest_change` (full record):")
        md.append("")
        md.append("```json")
        md.append(_j(_compact_change(body["latest_change"])) if body["latest_change"] else "null")
        md.append("```")
        md.append("")

    md.append("## 7. GET /v1/deadlines?days_ahead=30&limit=5 — upcoming effective dates and comment deadlines")
    md.append("")
    md.append("```bash")
    md.append('curl -s "$BASE_URL/v1/deadlines?days_ahead=30&limit=5"')
    md.append("```")
    md.append("")
    md.append("```json")
    md.append(_j({"as_of": deadlines["as_of"], "summary": deadlines["summary"], "evidence": deadlines["evidence"]}))
    md.append("```")
    md.append("")
    md.append("Effective-date deadlines (top 5):")
    md.append("")
    md.extend(
        _table(
            deadlines["effective_deadlines"],
            ["score", "band", "doc", "type", "effective_on", "days_left", "sig", "title"],
            ["compliance_urgency_score", "urgency_band", "document_number", "type_code", "deadline_date", "days_remaining", "significant", "title"],
        )
    )
    md.append("")
    md.append("Comment-period deadlines (top 5):")
    md.append("")
    md.extend(
        _table(
            deadlines["comment_deadlines"],
            ["score", "band", "doc", "type", "comments_close_on", "days_left", "sig", "title"],
            ["compliance_urgency_score", "urgency_band", "document_number", "type_code", "deadline_date", "days_remaining", "significant", "title"],
        )
    )
    md.append("")
    md.append("Full record of the top effective-date deadline:")
    md.append("")
    md.append("```json")
    md.append(_j(deadlines["effective_deadlines"][0]))
    md.append("```")
    md.append("")
    md.append("Full record of the top comment deadline:")
    md.append("")
    md.append("```json")
    md.append(_j(deadlines["comment_deadlines"][0]))
    md.append("```")
    md.append("")

    md.append("## 8. Error responses")
    md.append("")
    md.append("`GET /v1/rin-timeline?rin=3076-AA3` (malformed RIN) → HTTP 422:")
    md.append("")
    md.append("```json")
    md.append(_j(err_rin))
    md.append("```")
    md.append("")
    md.append("`GET /v1/changes?document_type=COMMENT` (unknown type token) → HTTP 422:")
    md.append("")
    md.append("```json")
    md.append(_j(err_type))
    md.append("```")
    md.append("")
    md.append("`GET /v1/changes?since=2026-12-20&until=2026-12-01` (since after until) → HTTP 422:")
    md.append("")
    md.append("```json")
    md.append(_j(err_since))
    md.append("```")
    md.append("")
    md.append("`GET /v1/deadlines?days_ahead=0` (out of range) → HTTP 422:")
    md.append("")
    md.append("```json")
    md.append(_j(err_days))
    md.append("```")
    md.append("")
    md.append(
        "Validation failures return HTTP **422** (`detail` string or Pydantic error list); when `RAPIDAPI_PROXY_SECRET` is "
        "configured, a missing/invalid `X-RapidAPI-Proxy-Secret` returns **401**; if the Federal Register API is "
        "unavailable (HTTP 5xx/429 after retries) the API returns **503**; a query condition the Federal Register API "
        "rejects (HTTP 400) is surfaced as **422**."
    )
    md.append("")

    md.append("## 9. Reproduce")
    md.append("")
    md.append("```bash")
    md.append("cd monetization_2500/rapidapi-04-federal-register-diff")
    md.append("python3 -m pytest -q                  # mocked + live tests")
    md.append("python3 -m pytest -q -m 'not live'    # mocked only (offline)")
    md.append("uvicorn app.main:app --reload --port 8000")
    md.append("curl -s http://127.0.0.1:8000/health")
    md.append('curl -s "http://127.0.0.1:8000/v1/changes?days=30&limit=5"')
    md.append('curl -s "http://127.0.0.1:8000/v1/rin-timeline?rin=3076-AA32"')
    md.append('curl -s "http://127.0.0.1:8000/v1/deadlines?days_ahead=30&limit=5"')
    md.append("python3 scripts/build_docs.py        # docs/openapi.json + docs/SAMPLE_OUTPUT.md 재생성")
    md.append("```")
    md.append("")

    (DOCS / "SAMPLE_OUTPUT.md").write_text("\n".join(md), encoding="utf-8")

    print("wrote docs/openapi.json and docs/SAMPLE_OUTPUT.md")
    print("pytest:", pytest_summary)
    print("changes summary:", json.dumps(changes["summary"]))
    print("changed-only summary:", json.dumps(changed_only["summary"]))
    print("deadlines summary:", json.dumps(deadlines["summary"]))


if __name__ == "__main__":
    main()
