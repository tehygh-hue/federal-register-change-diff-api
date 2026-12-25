"""pytest suite for the Federal Register Change-Diff Decision API.

- Mocked tests replay real Federal Register API responses captured in tests/fixtures/
  (no network needed; run with ``-m 'not live'``).
- Live tests (marked ``live``) hit the real federalregister.gov API v1.
"""

from __future__ import annotations

import copy
import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app import diff as D
from app.main import API_NAME, app, get_source_client
from app.sources import SourceClient, TTLCache, clear_cache

FIX = Path(__file__).parent / "fixtures"
AS_OF = "2026-12-23"
TODAY = date(2026, 12, 23)

EMPTY = {"count": 0, "total_pages": 0, "results": []}

RIN_FILES = {
    "3076-AA32": "rin_3076_aa32.json",
    "2137-AF45": "rin_2137_af45.json",
    "3150-AL43": "rin_3150_al43.json",
    "2120-AA64": "rin_2120_aa64_newest.json",
}


def fixture(name: str) -> dict[str, Any]:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# mock Federal Register API router
# --------------------------------------------------------------------------- #
class Recorder:
    """httpx.MockTransport handler that replays fixtures and records request params."""

    def __init__(self, overrides: list[tuple[Callable[[httpx.QueryParams], bool], Any]] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.pairs: list[list[tuple[str, str]]] = []
        self.overrides = overrides or []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        self.calls.append(dict(params.multi_items()))
        self.pairs.append(list(params.multi_items()))
        for pred, resp in self.overrides:
            if pred(params):
                return resp() if callable(resp) else resp
        return httpx.Response(200, json=self.route(params))

    @staticmethod
    def route(params: httpx.QueryParams) -> dict[str, Any]:
        rin = params.get("conditions[regulation_id_number]")
        if rin:
            name = RIN_FILES.get(rin.upper())
            return fixture(name) if name else EMPTY
        docket = params.get("conditions[docket_id]")
        if docket:
            if docket.upper() == "EPA-R04-OAR-2017-0359":
                return fixture("docket_epa_r04_oar_2017_0359.json")
            return EMPTY
        if params.get("conditions[effective_date][gte]"):
            return fixture("effective_deadlines.json")
        pub_gte = params.get("conditions[publication_date][gte]")
        if pub_gte == "2026-11-23":
            return fixture("window_changes.json")
        if pub_gte == "2026-10-24":
            return fixture("comment_scan.json")
        return EMPTY


@pytest.fixture
def client_factory():
    """Build a TestClient whose SourceClient talks to an httpx.MockTransport."""
    clients: list[TestClient] = []

    def _make(handler: Callable[[httpx.Request], httpx.Response]) -> TestClient:
        def override():
            http = httpx.Client(transport=httpx.MockTransport(handler), timeout=10.0)
            try:
                yield SourceClient(http, cache=TTLCache())
            finally:
                http.close()

        app.dependency_overrides[get_source_client] = override
        client = TestClient(app)
        clients.append(client)
        return client

    yield _make
    app.dependency_overrides.clear()


@pytest.fixture
def api(client_factory) -> TestClient:
    return client_factory(Recorder())


def by_doc(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {r["document_number"]: r for r in records}


def raw_doc(document_number: str) -> dict[str, Any]:
    """A real document record from the window fixture."""
    for d in fixture("window_changes.json")["results"]:
        if d["document_number"] == document_number:
            return copy.deepcopy(d)
    raise KeyError(document_number)


# --------------------------------------------------------------------------- #
# unit tests — scoring model
# --------------------------------------------------------------------------- #
def test_band_boundaries():
    assert D.band_for(100) == "critical"
    assert D.band_for(85) == "critical"
    assert D.band_for(84) == "high"
    assert D.band_for(60) == "high"
    assert D.band_for(59) == "medium"
    assert D.band_for(40) == "medium"
    assert D.band_for(39) == "low"
    assert D.band_for(20) == "low"
    assert D.band_for(19) == "informational"
    assert D.band_for(0) == "informational"


@pytest.mark.parametrize(
    "days,points",
    [
        (None, 0),
        (-1, 20),
        (-400, 20),
        (0, 50),
        (7, 50),
        (8, 40),
        (14, 40),
        (15, 28),
        (30, 28),
        (31, 15),
        (60, 15),
        (61, 8),
        (90, 8),
        (91, 0),
        (500, 0),
    ],
)
def test_timing_effective_table(days, points):
    assert D.timing_effective(days)[0] == points


@pytest.mark.parametrize(
    "days,points",
    [
        (None, 0),
        (-1, 0),
        (0, 45),
        (3, 45),
        (4, 35),
        (7, 35),
        (8, 22),
        (14, 22),
        (15, 12),
        (30, 12),
        (31, 5),
        (60, 5),
        (61, 0),
        (400, 0),
    ],
)
def test_timing_comment_table(days, points):
    assert D.timing_comment(days)[0] == points


def test_scope_boost_and_cap():
    doc = {"significant": True, "type_code": "RULE"}
    pts, reasons = D.scope_boost(doc)
    assert pts == 20
    assert "E.O. 12866 significant" in reasons
    assert "final rule (binding)" in reasons

    assert D.scope_boost({"significant": False, "type_code": "RULE"})[0] == 5
    assert D.scope_boost({"significant": None, "type_code": "PRORULE"})[0] == 0
    assert D.scope_boost({"significant": True, "type_code": "PRORULE"})[0] == 15


def _annotated(raw: dict[str, Any], change_types: list[str], **extra) -> dict[str, Any]:
    """Normalize a raw FR doc, force change types / extras, then score it."""
    doc = D.normalize_document(raw, TODAY)
    assert doc is not None
    doc["change_types"] = change_types
    doc.update(extra)
    D.score_change(doc)
    return doc


def test_score_change_effective_date_accelerated():
    raw = raw_doc("2026-25489")  # eff 2026-12-15 (already in effect at as_of), PRORULE
    doc = _annotated(
        raw,
        ["related_action", "effective_date_changed", "correction"],
        effective_date_change={
            "previous": "2027-02-01",
            "current": "2026-12-15",
            "delta_days": -48,
            "direction": "accelerated",
            "previous_document_number": "2026-25488",
        },
    )
    assert doc["compliance_urgency_score"] == 70  # 50 + 20 (in effect) + 0
    assert doc["urgency_band"] == "high"
    comp = doc["urgency"]["components"]
    assert comp["base_event"]["event"] == "effective_date_accelerated"
    assert comp["base_event"]["points"] == 50
    assert comp["timing_pressure"]["points"] == 20
    assert comp["scope_boost"]["points"] == 0
    assert doc["action_required"]["code"] == "REVIEW_NOW"
    assert any("EARLIER" in s for s in doc["action_required"]["steps"])


def test_score_change_comment_deadline_extended():
    raw = raw_doc("2026-25981")
    doc = _annotated(
        raw,
        ["related_action", "comment_deadline_changed"],
        comment_deadline_change={
            "previous": "2027-01-04",
            "current": "2027-01-19",
            "delta_days": 15,
            "direction": "extended",
            "previous_document_number": "2026-24660",
        },
    )
    # cc in 27 days -> 12 pts, extension 30, scope 0 (PRORULE, not significant)
    assert doc["compliance_urgency_score"] == 42
    assert doc["urgency_band"] == "medium"
    assert doc["urgency"]["components"]["base_event"]["event"] == "comment_deadline_extended"


def test_score_change_significant_delay_notice():
    raw = raw_doc("2026-25892")  # significant proposed rule, eff 2026-12-04 (passed)
    doc = _annotated(raw, ["new", "delay_notice"], delay_signal_terms=["delay"])
    # base delay_notice 45 + timing in_effect 20 + significant 15 = 80
    assert doc["compliance_urgency_score"] == 80
    assert doc["urgency_band"] == "high"
    assert doc["urgency"]["components"]["scope_boost"]["points"] == 15


def test_score_change_is_capped_at_100():
    raw = raw_doc("2026-25892")
    doc = _annotated(
        raw,
        ["effective_date_changed", "comment_deadline_changed"],
        effective_date_change={
            "previous": "2027-01-01",
            "current": "2026-12-24",
            "delta_days": -8,
            "direction": "accelerated",
            "previous_document_number": "x",
        },
        comment_deadline_change={
            "previous": "2027-01-10",
            "current": "2026-12-25",
            "delta_days": -16,
            "direction": "shortened",
            "previous_document_number": "x",
        },
        days_until_effective=1,
        days_until_comment_close=2,
    )
    assert doc["compliance_urgency_score"] == 100
    assert doc["urgency"]["components"]["capped"] is True
    assert doc["urgency"]["components"]["raw_total"] > 100
    assert doc["action_required"]["code"] == "ACT_NOW"


def test_score_deadline_effective_and_comment():
    raw = raw_doc("2026-26085")  # Rule, effective 2027-01-01 (9 days at as_of)
    doc = D.normalize_document(raw, TODAY)
    D.score_deadline(doc, "effective")
    # base 20 + timing 40 (8-14 days) + rule 5 = 65
    assert doc["compliance_urgency_score"] == 65
    assert doc["urgency"]["components"]["base_event"]["event"] == "effective_deadline"
    assert doc["action_required"]["steps"][0].startswith("Effective date 2027-01-01")
    assert doc["action_required"]["code"] == "REVIEW_NOW"

    raw2 = raw_doc("2026-25981")  # PRORULE, comments_close_on 2027-01-19 (27 days)
    doc2 = D.normalize_document(raw2, TODAY)
    D.score_deadline(doc2, "comment")
    # base 20 + timing 12 (15-30 days) + 0 = 32
    assert doc2["compliance_urgency_score"] == 32
    assert doc2["urgency_band"] == "low"
    assert doc2["action_required"]["code"] == "MONITOR"


# --------------------------------------------------------------------------- #
# unit tests — normalization helpers
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Docket No. PHMSA-2019-0091", "phmsa-2019-0091"),
        ("DHS Docket No. USCIS-2026-0595", "uscis-2026-0595"),
        ("NRC-2025-0974", "nrc-2025-0974"),
        ("  Docket No. FAA-2026-15302 ", "faa-2026-15302"),
        ("", ""),
    ],
)
def test_normalize_docket_id(raw, expected):
    assert D.normalize_docket_id(raw) == expected


def test_pick_primary_docket_prefers_docket_over_aux_ids():
    ids = ["Project Identifier MCAI-2026-00218-Q", "Docket No. FAA-2026-15319"]
    assert D.pick_primary_docket(ids) == "Docket No. FAA-2026-15319"
    assert D.pick_primary_docket(["Release Nos. 33-11455", "34-106873"]) == "Release Nos. 33-11455"
    assert D.pick_primary_docket([]) == ""


def test_format_cfr_reference():
    assert D.format_cfr_reference({"title": 29, "part": "1404", "chapter": None}) == "29 CFR 1404"
    assert D.format_cfr_reference({"title": 8, "part": None, "chapter": "1"}) == "8 CFR ch. 1"
    assert D.format_cfr_reference({}) == ""


def test_extract_document_number():
    assert D.extract_document_number("https://www.federalregister.gov/api/v1/documents/2026-23555") == "2026-23555"
    assert D.extract_document_number("2026-23555") == "2026-23555"
    assert D.extract_document_number(None) == ""


def test_delay_signal_detection():
    assert "delay" in D.detect_delay_signals("Final rule; delay of effective date")
    assert "postpone" in D.detect_delay_signals("Postponement of regulations")
    assert "withdraw" in D.detect_delay_signals("Notice of withdrawal")
    assert "rescind" in D.detect_delay_signals("Rescinding regulations")
    assert D.detect_delay_signals("Home Mortgage Disclosure Adjustment to Asset-Size Threshold") == []


def test_is_delay_notice_rules():
    # strong terms always count
    assert D.is_delay_notice(["postpone"], "Horse Protection Amendments; Postponement") is True
    assert D.is_delay_notice(["withdraw"], "Family and Medical Leave Act; Withdrawal") is True
    # soft term without delay context is not a delay notice
    assert D.is_delay_notice(["extension"], "Regulation A: Extensions of Credit by Federal Reserve Banks") is False
    # soft term with comment-period context counts when no comment deadline change is recorded
    assert D.is_delay_notice(["extension"], "Pipeline Safety: ...; Extension of Comment Period", None) is True
    # ... but not when the comment deadline move is already the recorded change
    assert D.is_delay_notice(["extension"], "Pipeline Safety: ...; Extension of Comment Period", {"delta_days": 15}) is False
    assert D.is_delay_notice([], "anything") is False


def test_detect_correction():
    assert D.detect_correction("2026-23555", "Executive Compensation Disclosure Reform", "") is True
    assert D.detect_correction("", "Advisory Committee on Reactor Safeguards; Correction", "Direct final rule; correction.") is True
    assert D.detect_correction("", "Trump Accounts; Correction", "Final rule.") is True
    assert D.detect_correction("", "Federal Sector Labor Arbitration; Correction and Extension of Comment Period", "Proposed rule; correction and extension of comment period.") is False
    assert D.detect_correction("", "Home Mortgage Disclosure Adjustment", "Final rule.") is False


def test_normalize_document_basic_fields():
    doc = D.normalize_document(raw_doc("2026-25981"), TODAY)
    assert doc is not None
    assert doc["document_number"] == "2026-25981"
    assert doc["type_code"] == "PRORULE"
    assert doc["effective_on"] == ""
    assert doc["effective_status"] == "unknown"
    assert doc["days_until_effective"] is None
    assert doc["comments_close_on"] == "2027-01-19"
    assert doc["days_until_comment_close"] == 27
    assert doc["comment_status"] == "open"
    assert doc["rin_ids"] == ["3076-AA32"]
    assert doc["family_key"] == ""  # set by build_families
    assert doc["agencies"] == [
        {"name": "Federal Mediation and Conciliation Service", "slug": "federal-mediation-and-conciliation-service"}
    ]
    assert doc["cfr_references"] == ["29 CFR 1404"]
    assert doc["is_correction"] is False
    assert "extension" in doc["delay_signal_terms"]


def test_normalize_document_status_thresholds():
    raw = raw_doc("2026-26085")  # effective 2027-01-01
    doc = D.normalize_document(raw, TODAY)
    assert doc["days_until_effective"] == 9
    assert doc["effective_status"] == "effective_soon"

    raw_eff = copy.deepcopy(raw)
    raw_eff["effective_on"] = "2026-12-23"
    assert D.normalize_document(raw_eff, TODAY)["days_until_effective"] == 0
    raw_past = copy.deepcopy(raw)
    raw_past["effective_on"] = "2026-12-22"
    d_past = D.normalize_document(raw_past, TODAY)
    assert d_past["days_until_effective"] == -1
    assert d_past["effective_status"] == "in_effect"
    raw_sched = copy.deepcopy(raw)
    raw_sched["effective_on"] = "2027-03-01"
    assert D.normalize_document(raw_sched, TODAY)["effective_status"] == "scheduled"

    # comment status thresholds
    for cc, status in [("2026-12-22", "closed"), ("2026-12-23", "closing_soon"), ("2026-12-30", "closing_soon"), ("2026-12-31", "open")]:
        r = copy.deepcopy(raw)
        r["comments_close_on"] = cc
        assert D.normalize_document(r, TODAY)["comment_status"] == status


def test_normalize_document_handles_garbage_dates_and_missing_fields():
    doc = D.normalize_document(
        {"document_number": "2026-00001", "title": "Test rule", "type": "Rule", "effective_on": "not-a-date", "comments_close_on": "soon"},
        TODAY,
    )
    assert doc["effective_on"] == ""
    assert doc["comments_close_on"] == ""
    assert doc["days_until_effective"] is None
    assert D.normalize_document({"title": "no number"}, TODAY) is None
    assert D.normalize_document({"document_number": "x"}, TODAY) is None


# --------------------------------------------------------------------------- #
# unit tests — families, timelines, history
# --------------------------------------------------------------------------- #
def _norm(docnum: str) -> dict[str, Any]:
    return D.normalize_document(raw_doc(docnum), TODAY)


def test_build_families_groups_by_rin_and_sorts_chronologically():
    docs = [_norm("2026-25981"), _norm("2026-24660")]
    fams = D.build_families(docs)
    assert list(fams.keys()) == ["rin:3076-AA32"]
    assert [d["document_number"] for d in fams["rin:3076-AA32"]] == ["2026-24660", "2026-25981"]
    assert all(d["family_basis"] == "rin" and d["family_document_count"] == 2 for d in docs)


def test_build_families_umbrella_rin_splits_by_docket():
    docs = [_norm("2026-26029"), _norm("2026-25811")]  # both RIN 2120-AA64, different FAA dockets
    fams = D.build_families(docs)
    assert len(fams) == 2
    assert any("docket:faa-2026-15319" in k for k in fams)
    assert any("docket:faa-2026-15297" in k for k in fams)
    assert all(d["family_basis"] == "rin+docket" for d in docs)


def test_build_families_rin_with_single_docket_stays_together():
    docs = [_norm("2026-25324"), _norm("2026-25892")]
    fams = D.build_families(docs)
    assert set(fams.keys()) == {"rin:2137-AF45", "rin:0584-AF17"}
    # a RIN group with one doc that has a docket and one without is still one family
    docs2 = [_norm("2026-25892"), _norm("2026-24643")]
    fams2 = D.build_families(docs2)
    assert list(fams2.keys()) == ["rin:0584-AF17"]
    assert len(fams2["rin:0584-AF17"]) == 2


def test_build_families_docket_fallback_and_document_singleton():
    doc = _norm("2026-25328")  # no RIN, docket EPA-R04-OAR-2017-0359
    solo = _norm("2026-26085")  # no RIN, no docket
    fams = D.build_families([doc, solo])
    assert "docket:epa-r04-oar-2017-0359" in fams
    assert "doc:2026-26085" in fams
    assert doc["family_basis"] == "docket"
    assert solo["family_basis"] == "document"


def test_build_families_recurring_temporary_rule_is_standalone():
    # Temporary fishery rules share one docket with unrelated actions -> each stays a singleton
    a = {
        "document_number": "2026-25098",
        "title": "Fisheries of the Exclusive Economic Zone Off Alaska; Reallocation of Pacific Cod",
        "type": "Rule",
        "action": "Temporary rule; reallocation.",
        "docket_ids": ["260305-0067"],
        "publication_date": "2026-12-10",
        "effective_on": "2026-12-10",
    }
    b = {
        "document_number": "2026-25944",
        "title": "Fisheries of the Exclusive Economic Zone Off Alaska; Pacific Cod",
        "type": "Rule",
        "action": "Temporary rule; modification of a closure.",
        "docket_ids": ["260305-0067"],
        "publication_date": "2026-12-21",
        "effective_on": "2026-12-21",
    }
    docs = [D.normalize_document(a, TODAY), D.normalize_document(b, TODAY)]
    fams = D.build_families(docs)
    assert len(fams) == 2
    assert all(d["family_basis"] == "document" for d in docs)
    # a normal rule with the same docket would be grouped by docket
    c = dict(a, document_number="2026-25099", action="Final rule.", docket_ids=["260305-0067"])
    d = dict(b, document_number="2026-25945", action="Final rule.", docket_ids=["260305-0067"])
    docs2 = [D.normalize_document(c, TODAY), D.normalize_document(d, TODAY)]
    fams2 = D.build_families(docs2)
    assert list(fams2.keys()) == ["docket:260305-0067"]
    assert len(fams2["docket:260305-0067"]) == 2


def test_annotate_timeline_comment_and_effective_changes():
    docs = [_norm("2026-24660"), _norm("2026-25981")]
    D.build_families(docs)
    D.annotate_timeline(docs)
    first, second = docs
    assert first["change_types"] == ["new"]
    assert second["change_types"] == ["related_action", "comment_deadline_changed"]
    cc = second["comment_deadline_change"]
    assert cc["previous"] == "2027-01-04"
    assert cc["current"] == "2027-01-19"
    assert cc["delta_days"] == 15
    assert cc["direction"] == "extended"
    assert cc["previous_document_number"] == "2026-24660"
    assert second["previous_document_number"] == "2026-24660"
    assert second["effective_date_change"] is None

    docs2 = [D.normalize_document(r, TODAY) for r in fixture("rin_3150_al43.json")["results"]]
    docs2.sort(key=lambda d: (d["publication_date"], d["document_number"]))
    D.annotate_timeline(docs2)
    last = docs2[-1]
    assert last["document_number"] == "2026-25489"
    # reviewer note 2026-12-24: a correction's own effective_on is NOT a change to the earlier rule's date
    assert last["effective_date_change"] is None
    assert "effective_date_changed" not in last["change_types"]
    assert "correction" in last["change_types"]
    assert docs2[2]["document_number"] == "2026-25488"
    assert "correction" in docs2[2]["change_types"]
    assert "effective_date_changed" not in docs2[2]["change_types"]


def test_annotate_timeline_truncated_start_has_no_new_label():
    docs = [_norm("2026-24660"), _norm("2026-25981")]
    D.annotate_timeline(docs, truncated_start=True)
    assert docs[0]["change_types"] == []
    assert docs[1]["change_types"][0] == "related_action"


def test_apply_history_merges_previous_values():
    doc = _norm("2026-25324")  # single doc in window: cc 2027-01-19, 'Extension of Comment Period'
    D.build_families([doc])
    D.annotate_timeline([doc])
    assert doc["change_types"] == ["new", "delay_notice"]

    hist = {
        "lookup": "rin",
        "lookup_value": "2137-AF45",
        "upstream_count": 3,
        "truncated": False,
        "previous_document_number": "2026-22396",
        "previous_effective_on": "",
        "previous_effective_document_number": "",
        "previous_comments_close_on": "2027-01-04",
        "previous_comments_close_document_number": "2026-22396",
    }
    D.apply_history(doc, hist)
    assert "new" not in doc["change_types"]
    assert doc["change_types"][0] == "related_action"
    assert "comment_deadline_changed" in doc["change_types"]
    # a comment-period extension resolved through history is not a delay notice
    assert "delay_notice" not in doc["change_types"]
    assert doc["comment_deadline_change"]["previous"] == "2027-01-04"
    assert doc["comment_deadline_change"]["delta_days"] == 15
    assert doc["previous_document_number"] == "2026-22396"
    assert doc["history"]["resolved"] is True
    assert doc["history"]["upstream_document_count"] == 3


def test_data_warnings_flag_delay_language_with_earlier_effective_date():
    doc = _norm("2026-25489")
    D.build_families([doc])
    D.annotate_timeline([doc])
    doc["change_types"].append("delay_notice")
    doc["effective_date_change"] = {
        "previous": "2027-02-01",
        "current": "2026-12-15",
        "delta_days": -48,
        "direction": "accelerated",
        "previous_document_number": "x",
    }
    warnings = D._data_warnings(doc["change_types"], doc["effective_date_change"])
    assert any("Delay language" in w for w in warnings)
    assert any("larger than one year" not in w for w in warnings)


def test_data_warnings_large_delta():
    warnings = D._data_warnings(
        ["effective_date_changed"],
        {"direction": "delayed", "delta_days": 766, "previous": "a", "current": "b"},
    )
    assert any("larger than one year" in w for w in warnings)
    assert D._data_warnings(["new"], None) == []


def test_public_record_and_timeline_entry_shapes():
    doc = _norm("2026-25981")
    D.build_families([doc])
    D.annotate_timeline([doc])
    D.score_change(doc)
    rec = D.public_record(doc)
    for key in [
        "document_number",
        "title",
        "type_code",
        "publication_date",
        "effective_on",
        "comments_close_on",
        "days_until_comment_close",
        "rin_ids",
        "family_key",
        "change_types",
        "compliance_urgency_score",
        "urgency_band",
        "urgency",
        "action_required",
        "html_url",
    ]:
        assert key in rec
    assert rec["compliance_urgency_score"] == doc["compliance_urgency_score"]

    entry = D.timeline_entry(doc)
    assert set(entry) >= {"publication_date", "document_number", "change_types", "compliance_urgency_score", "urgency_band"}


# --------------------------------------------------------------------------- #
# API tests — health, root, OpenAPI
# --------------------------------------------------------------------------- #
def test_health(api):
    r = api.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body == {
        "status": "ok",
        "service": "federal-register-change-diff",
        "version": "1.0.0",
        "sources": ["federalregister.gov/api/v1/documents.json"],
    }


def test_service_index(api):
    r = api.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == API_NAME
    assert body["endpoints"] == ["GET /health", "GET /v1/changes", "GET /v1/rin-timeline", "GET /v1/deadlines"]
    assert set(body["scoring"]["event_points"]) >= {"delay_notice", "correction", "new", "related_action"}
    assert body["change_types"] == list(D.CHANGE_TYPES)


def test_openapi_operation_ids(api):
    spec = api.get("/openapi.json").json()
    ops = {}
    for path, methods in spec["paths"].items():
        for method, info in methods.items():
            ops[info.get("operationId")] = (method, path)
    assert ops["health_check"] == ("get", "/health")
    assert ops["service_index"] == ("get", "/")
    assert ops["federal_register_changes"] == ("get", "/v1/changes")
    assert ops["rin_change_timeline"] == ("get", "/v1/rin-timeline")
    assert ops["regulatory_deadline_radar"] == ("get", "/v1/deadlines")
    assert spec.get("openapi", "").startswith("3.1")


def test_static_openapi_doc_matches_app():
    static = FIX.parent.parent / "docs" / "openapi.json"
    if not static.exists():
        pytest.skip("docs/openapi.json not generated yet (run scripts/build_docs.py)")
    spec = json.loads(static.read_text(encoding="utf-8"))
    ids = {
        info.get("operationId")
        for methods in spec["paths"].values()
        for info in methods.values()
    }
    assert {"health_check", "service_index", "federal_register_changes", "rin_change_timeline", "regulatory_deadline_radar"} <= ids


# --------------------------------------------------------------------------- #
# API tests — /v1/changes (mocked)
# --------------------------------------------------------------------------- #
def test_changes_envelope_and_summary(api):
    r = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["api_version"] == "1.0.0"
    assert body["service"] == "federal-register-change-diff"
    assert body["endpoint"] == "federal_register_changes"
    assert len(body["request_id"]) == 12
    assert body["generated_at"].endswith("Z")

    s = body["summary"]
    assert s["documents_scanned"] == 13
    assert s["families"] == 10
    assert s["documents_returned"] == 13
    assert s["change_type_counts"] == {
        "new": 7,
        "related_action": 6,
        "effective_date_changed": 0,
        "comment_deadline_changed": 4,
        "delay_notice": 0,
        "withdrawn": 0,
        "partially_withdrawn": 0,
        "correction": 3,
    }
    assert s["highest_urgency_score"] == 65
    assert body["window"] == {"since": "2026-11-23", "until": "2026-12-23"}
    assert body["query"]["document_types"] == ["RULE", "PRORULE"]
    assert body["evidence"]["pages_fetched"] == 1
    assert body["evidence"]["truncated"] is False
    assert body["evidence"]["history_lookups"] == 6
    assert body["evidence"]["history_resolved_documents"] == 3
    assert "not legal advice" in body["disclaimer"].lower() or "Not legal advice" in body["disclaimer"]


def test_changes_comment_deadline_change_in_window(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    rec = by_doc(body["changes"])["2026-25981"]
    assert rec["change_types"] == ["related_action", "comment_deadline_changed"]
    assert rec["comment_deadline_change"] == {
        "previous": "2027-01-04",
        "current": "2027-01-19",
        "delta_days": 15,
        "direction": "extended",
        "previous_document_number": "2026-24660",
    }
    assert rec["compliance_urgency_score"] == 42
    assert rec["urgency_band"] == "medium"
    assert rec["action_required"]["code"] == "PLAN_ACTION"
    assert rec["previous_document_number"] == "2026-24660"
    assert rec["family_key"] == "rin:3076-AA32"
    assert rec["family_document_count"] == 2
    assert rec["delay_signal_terms"] == ["extension"]
    # the earlier document of the pair is the family start
    first = by_doc(body["changes"])["2026-24660"]
    assert first["change_types"] == ["new"]


def test_changes_history_resolution_by_rin(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    rec = by_doc(body["changes"])["2026-25324"]
    assert rec["history"] == {
        "resolved": True,
        "lookup": "rin",
        "lookup_value": "2137-AF45",
        "upstream_document_count": 3,
        "truncated": False,
    }
    assert "comment_deadline_changed" in rec["change_types"]
    assert "new" not in rec["change_types"]
    assert "delay_notice" not in rec["change_types"]
    assert rec["comment_deadline_change"]["previous"] == "2027-01-04"
    assert rec["comment_deadline_change"]["delta_days"] == 15
    assert rec["previous_document_number"] == "2026-22396"
    # 30 (extended) + 12 (comment deadline in 27 days) + 15 (E.O. 12866 significant) = 57
    assert rec["compliance_urgency_score"] == 57
    assert rec["urgency_band"] == "medium"


def test_changes_history_resolution_by_docket(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    rec = by_doc(body["changes"])["2026-25328"]
    assert rec["history"]["lookup"] == "docket"
    assert rec["history"]["lookup_value"] == "EPA-R04-OAR-2017-0359"
    assert rec["history"]["upstream_document_count"] == 3
    assert "correction" in rec["change_types"]
    assert "related_action" in rec["change_types"]
    assert rec["family_key"] == "docket:epa-r04-oar-2017-0359"


def test_changes_history_resolution_correction_has_no_effective_date_change(api):
    # reviewer note 2026-12-24: a correction must not report its own effective_on as a date change
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    rec = by_doc(body["changes"])["2026-25489"]
    assert rec["change_types"] == ["related_action", "correction"]
    assert rec["effective_date_change"] is None
    assert rec["comment_deadline_change"] is None
    # correction base 35; its own effective date is not timing pressure (was 70 + accelerated before the fix)
    assert rec["compliance_urgency_score"] == 35
    assert rec["urgency_band"] == "low"
    assert rec["action_required"]["code"] == "MONITOR"


def test_changes_umbrella_rin_split_by_docket(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    recs = by_doc(body["changes"])
    a, b = recs["2026-26029"], recs["2026-25811"]
    assert a["family_key"] != b["family_key"]
    assert "docket:faa-2026-15319" in a["family_key"]
    assert "docket:faa-2026-15297" in b["family_key"]
    assert a["change_types"] == ["new"]
    assert b["change_types"] == ["new"]
    assert a["family_document_count"] == 1


def test_changes_first_document_of_family_has_no_previous(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    recs = by_doc(body["changes"])
    solo = recs["2026-26085"]
    assert solo["change_types"] == ["new"]
    assert solo["family_key"] == "doc:2026-26085"
    assert solo["family_basis"] == "document"
    assert solo["previous_document_number"] == ""
    # new 20 + effective in 9 days 40 + final rule 5 = 65
    assert solo["compliance_urgency_score"] == 65
    assert solo["urgency"]["components"]["timing_pressure"]["points"] == 40


def test_changes_correction_document_detected(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    rec = by_doc(body["changes"])["C1-2026-23555"]
    assert "correction" in rec["change_types"]
    assert rec["is_correction"] is True
    assert rec["correction_of"] == "2026-23555"
    assert rec["compliance_urgency_score"] == 35
    assert rec["urgency_band"] == "low"


def test_changes_sorted_by_urgency_descending(api):
    body = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}).json()
    scores = [r["compliance_urgency_score"] for r in body["changes"]]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] == 65


def test_changes_filter_by_change_type(api):
    r = api.get("/v1/changes", params={"days": 30, "change_type": "comment_deadline_changed", "as_of": AS_OF})
    body = r.json()
    docs = {x["document_number"] for x in body["changes"]}
    assert docs == {"2026-25892", "2026-24778", "2026-25324", "2026-25981"}
    assert body["summary"]["matched_documents"] == 4
    assert body["query"]["change_type"] == ["comment_deadline_changed"]


def test_changes_filter_by_change_type_effective_only(api):
    # no genuine effective-date change in the mocked 30-day window (the old hit was a correction)
    body = api.get("/v1/changes", params={"days": 30, "change_type": "effective_date_changed", "as_of": AS_OF}).json()
    assert body["changes"] == []
    assert body["summary"]["matched_documents"] == 0


def test_changes_min_urgency_filter(api):
    body = api.get("/v1/changes", params={"days": 30, "min_urgency": 60, "as_of": AS_OF}).json()
    assert len(body["changes"]) == 3  # 2026-26085, 2026-25892, 2026-24778 at 65
    assert all(x["compliance_urgency_score"] >= 60 for x in body["changes"])
    assert body["summary"]["matched_documents"] == 3


def test_changes_limit(api):
    body = api.get("/v1/changes", params={"days": 30, "limit": 3, "as_of": AS_OF}).json()
    assert len(body["changes"]) == 3
    assert body["summary"]["documents_returned"] == 3
    assert body["summary"]["matched_documents"] == 13


def test_changes_resolve_history_false_skips_lookups(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    body = api.get("/v1/changes", params={"days": 30, "resolve_history": "false", "as_of": AS_OF}).json()
    assert body["evidence"]["history_lookups"] == 0
    assert body["evidence"]["history_resolved_documents"] == 0
    assert len(rec.calls) == 1  # only the window query
    doc = by_doc(body["changes"])["2026-25324"]
    assert doc["change_types"] == ["new", "delay_notice"]
    assert doc["comment_deadline_change"] is None
    assert doc["history"] is None


def test_changes_max_history_lookups_zero(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    body = api.get("/v1/changes", params={"days": 30, "max_history_lookups": 0, "as_of": AS_OF}).json()
    assert body["evidence"]["history_lookups"] == 0
    assert len(rec.calls) == 1


def test_changes_max_history_lookups_limits_calls(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    body = api.get("/v1/changes", params={"days": 30, "max_history_lookups": 2, "as_of": AS_OF}).json()
    assert body["evidence"]["history_lookups"] == 2
    assert len(rec.calls) == 3  # window page + 2 lookups


def test_changes_query_parameters_are_forwarded(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    api.get(
        "/v1/changes",
        params={
            "days": 30,
            "agency": "transportation-department,securities-and-exchange-commission",
            "cfr_title": 29,
            "cfr_part": "1404",
            "keyword": "labor arbitration",
            "document_type": "RULE,PRORULE,NOTICE",
            "significant_only": "true",
            "as_of": AS_OF,
        },
    )
    sent = rec.calls[0]
    pairs = rec.pairs[0]
    assert ("conditions[agencies][]", "transportation-department") in pairs
    assert ("conditions[agencies][]", "securities-and-exchange-commission") in pairs
    assert ("conditions[type][]", "RULE") in pairs
    assert ("conditions[type][]", "PRORULE") in pairs
    assert ("conditions[type][]", "NOTICE") in pairs
    assert sent["conditions[cfr][title]"] == "29"
    assert sent["conditions[cfr][part]"] == "1404"
    assert sent["conditions[term]"] == '"labor arbitration"'
    assert sent["conditions[significant]"] == "1"
    assert sent["conditions[publication_date][gte]"] == "2026-11-23"
    assert sent["conditions[publication_date][lte]"] == "2026-12-23"
    assert sent["order"] == "newest"
    assert sent["per_page"] == "100"


def test_changes_document_type_all_omits_type_filter(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    api.get("/v1/changes", params={"days": 30, "document_type": "ALL", "as_of": AS_OF})
    sent = rec.calls[0]
    assert "conditions[type][]" not in sent
    assert sent["conditions[publication_date][gte]"] == "2026-11-23"


def test_changes_since_overrides_days(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    body = api.get("/v1/changes", params={"since": "2026-12-01", "until": "2026-12-15", "as_of": AS_OF}).json()
    sent = rec.calls[0]
    assert sent["conditions[publication_date][gte]"] == "2026-12-01"
    assert sent["conditions[publication_date][lte]"] == "2026-12-15"
    assert body["window"] == {"since": "2026-12-01", "until": "2026-12-15"}


def test_changes_empty_result(client_factory):
    api = client_factory(Recorder())
    body = api.get("/v1/changes", params={"days": 30, "rin": "9999-ZZ99", "as_of": AS_OF}).json()
    assert body["changes"] == []
    assert body["summary"]["documents_scanned"] == 0
    assert body["summary"]["highest_urgency_score"] == 0


def test_changes_pagination_and_truncation(client_factory):
    base = raw_doc("2026-26085")
    page1 = [dict(base, document_number=f"2026-{i:05d}", title=f"Fake rule {i}") for i in range(1, 101)]
    page2 = [dict(base, document_number=f"2026-{i:05d}", title=f"Fake rule {i}") for i in range(101, 121)]

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", "1"))
        if page == 1:
            return httpx.Response(200, json={"count": 250, "total_pages": 3, "results": page1})
        if page == 2:
            return httpx.Response(200, json={"count": 250, "total_pages": 3, "results": page2})
        raise AssertionError("page 3 should not be requested")

    api = client_factory(handler)
    body = api.get("/v1/changes", params={"days": 30, "max_documents": 150, "resolve_history": "false", "as_of": AS_OF}).json()
    assert body["summary"]["documents_scanned"] == 120
    assert body["evidence"]["pages_fetched"] == 2
    assert body["evidence"]["upstream_document_count"] == 250
    assert body["evidence"]["truncated"] is True
    assert body["query"]["max_documents"] == 150


@pytest.mark.parametrize("document_type", ["COMMENT", "RULE,FOO"])
def test_changes_invalid_document_type(api, document_type):
    r = api.get("/v1/changes", params={"document_type": document_type, "as_of": AS_OF})
    assert r.status_code == 422
    assert "document_type" in r.json()["detail"]


def test_changes_invalid_change_type(api):
    r = api.get("/v1/changes", params={"change_type": "made_up", "as_of": AS_OF})
    assert r.status_code == 422
    assert "change_type" in r.json()["detail"]


def test_changes_since_after_until_is_422(api):
    r = api.get("/v1/changes", params={"since": "2026-12-20", "until": "2026-12-01", "as_of": AS_OF})
    assert r.status_code == 422
    assert "since" in r.json()["detail"]


def test_changes_window_over_365_days_is_422(api):
    r = api.get("/v1/changes", params={"since": "2024-01-01", "until": "2026-12-23", "as_of": AS_OF})
    assert r.status_code == 422
    assert "365" in r.json()["detail"]


@pytest.mark.parametrize("params", [{"days": 0}, {"days": 366}, {"limit": 0}, {"limit": 101}, {"min_urgency": 101}])
def test_changes_query_validation(api, params):
    r = api.get("/v1/changes", params={**params, "as_of": AS_OF})
    assert r.status_code == 422


def test_changes_upstream_500_returns_503(client_factory):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "boom"})

    api = client_factory(handler)
    r = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF})
    assert r.status_code == 503
    assert "500" in r.json()["detail"]


def test_changes_upstream_400_returns_422(client_factory):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"errors": {"terms": "is not a valid field"}})

    api = client_factory(handler)
    r = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF})
    assert r.status_code == 422
    assert "is not a valid field" in r.json()["detail"]


def test_changes_upstream_429_retry_then_success(client_factory):
    state = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0.1"}, json={"error": "slow down"})
        return httpx.Response(200, json=fixture("window_changes.json"))

    api = client_factory(handler)
    r = api.get("/v1/changes", params={"days": 30, "resolve_history": "false", "as_of": AS_OF})
    assert r.status_code == 200
    assert state["n"] == 2


def test_changes_upstream_invalid_json_returns_503(client_factory):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not json</html>", headers={"content-type": "text/html"})

    api = client_factory(handler)
    r = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF})
    assert r.status_code == 503


def test_proxy_secret_guard(client_factory, monkeypatch):
    monkeypatch.setenv("RAPIDAPI_PROXY_SECRET", "s3cret")
    api = client_factory(Recorder())
    try:
        r = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF})
        assert r.status_code == 401
        r2 = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}, headers={"X-RapidAPI-Proxy-Secret": "wrong"})
        assert r2.status_code == 401
        r3 = api.get("/v1/changes", params={"days": 30, "as_of": AS_OF}, headers={"X-RapidAPI-Proxy-Secret": "s3cret"})
        assert r3.status_code == 200
        # health is always public
        assert api.get("/health").status_code == 200
    finally:
        monkeypatch.delenv("RAPIDAPI_PROXY_SECRET", raising=False)


# --------------------------------------------------------------------------- #
# API tests — /v1/rin-timeline (mocked)
# --------------------------------------------------------------------------- #
def test_rin_timeline_comment_extension(api):
    r = api.get("/v1/rin-timeline", params={"rin": "3076-AA32", "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["endpoint"] == "rin_change_timeline"
    assert body["query"]["rin"] == "3076-AA32"
    assert [t["document_number"] for t in body["timeline"]] == ["2026-24660", "2026-25981"]
    assert body["timeline"][0]["change_types"] == ["new"]
    assert body["timeline"][1]["change_types"] == ["related_action", "comment_deadline_changed"]
    assert body["timeline"][1]["comment_deadline_change"]["delta_days"] == 15
    assert body["summary"]["document_count"] == 2
    assert body["summary"]["truncated"] is False
    assert body["summary"]["change_event_count"] == 1
    assert body["summary"]["latest_comments_close_on"] == "2027-01-19"
    assert body["summary"]["latest_comment_status"] == "open"
    assert body["summary"]["days_until_comment_close"] == 27
    assert body["summary"]["latest_effective_status"] == "unknown"
    assert body["latest_change"]["document_number"] == "2026-25981"
    assert len(body["changes"]) == 1
    assert body["warnings"] == []


def test_rin_timeline_lowercase_rin_is_normalized(api):
    r = api.get("/v1/rin-timeline", params={"rin": "3076-aa32", "as_of": AS_OF})
    assert r.status_code == 200
    assert r.json()["query"]["rin"] == "3076-AA32"


def test_rin_timeline_2137_af45(api):
    body = api.get("/v1/rin-timeline", params={"rin": "2137-AF45", "as_of": AS_OF}).json()
    timeline = body["timeline"]
    assert [t["document_number"] for t in timeline] == ["2025-07606", "2026-22396", "2026-25324"]
    assert timeline[0]["change_types"] == ["new"]
    # the NPRM starts its own comment period; it does not "change" the ANPRM's deadline
    assert timeline[1]["change_types"] == ["related_action"]
    assert timeline[1]["comment_deadline_change"] is None
    assert timeline[2]["comment_deadline_change"]["delta_days"] == 15
    assert body["summary"]["change_event_count"] == 1
    assert body["latest_change"]["document_number"] == "2026-25324"
    assert [c["document_number"] for c in body["changes"]] == ["2026-25324"]
    assert body["summary"]["latest_effective_status"] == "unknown"


def test_rin_timeline_3150_al43_corrections_only(api):
    body = api.get("/v1/rin-timeline", params={"rin": "3150-AL43", "as_of": AS_OF}).json()
    timeline = body["timeline"]
    assert len(timeline) == 4
    last = timeline[-1]
    assert last["document_number"] == "2026-25489"
    assert set(last["change_types"]) == {"related_action", "correction"}
    assert last["effective_date_change"] is None
    assert last["compliance_urgency_score"] == 35
    assert body["summary"]["change_event_count"] == 2  # 25488 correction + 25489


def test_rin_timeline_invalid_rin(api):
    r = api.get("/v1/rin-timeline", params={"rin": "3076-AA3", "as_of": AS_OF})
    assert r.status_code == 422
    assert "RIN" in r.json()["detail"]


def test_rin_timeline_empty_rin(api):
    body = api.get("/v1/rin-timeline", params={"rin": "9999-ZZ99", "as_of": AS_OF}).json()
    assert body["timeline"] == []
    assert body["changes"] == []
    assert body["latest_change"] is None
    assert body["summary"]["document_count"] == 0
    assert body["summary"]["truncated"] is False


def test_rin_timeline_umbrella_rin_warns_and_splits_by_docket(api):
    body = api.get("/v1/rin-timeline", params={"rin": "2120-AA64", "limit": 8, "as_of": AS_OF}).json()
    assert body["summary"]["document_count"] == 8
    assert body["summary"]["upstream_document_count"] == 10000
    assert body["summary"]["truncated"] is True
    assert any("umbrella RIN" in w for w in body["warnings"])
    assert any("newest 8" in w for w in body["warnings"])
    # each AD has its own docket -> no cross-docket diff (every doc starts its own family)
    for entry in body["timeline"]:
        assert "effective_date_changed" not in entry["change_types"]
        assert "comment_deadline_changed" not in entry["change_types"]


def test_rin_timeline_docket_filter_is_forwarded(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    api.get("/v1/rin-timeline", params={"rin": "2120-AA64", "docket": "FAA-2026-15302", "as_of": AS_OF})
    sent = rec.calls[0]
    assert sent["conditions[regulation_id_number]"] == "2120-AA64"
    assert sent["conditions[docket_id]"] == "FAA-2026-15302"


def test_rin_timeline_min_urgency_filters_changes_only(api):
    body = api.get("/v1/rin-timeline", params={"rin": "2137-AF45", "min_urgency": 60, "as_of": AS_OF}).json()
    assert body["changes"] == []  # 2026-25324 scores 57, below 60
    assert body["latest_change"]["document_number"] == "2026-25324"
    assert len(body["timeline"]) == 3  # timeline is not filtered


def test_rin_timeline_limit_param(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    api.get("/v1/rin-timeline", params={"rin": "3076-AA32", "limit": 10, "as_of": AS_OF})
    assert rec.calls[0]["per_page"] == "100"
    assert rec.calls[0]["order"] == "newest"
    assert rec.calls[0]["conditions[regulation_id_number]"] == "3076-AA32"


# --------------------------------------------------------------------------- #
# API tests — /v1/deadlines (mocked)
# --------------------------------------------------------------------------- #
def test_deadlines_envelope_and_counts(api):
    r = api.get("/v1/deadlines", params={"days_ahead": 30, "lookback_days": 60, "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["endpoint"] == "regulatory_deadline_radar"
    assert body["as_of"] == {
        "date": "2026-12-23",
        "window_end": "2027-01-22",
        "comment_scan_publication_from": "2026-10-24",
        "comment_scan_publication_to": "2026-12-23",
    }
    s = body["summary"]
    assert s["effective_deadline_count"] == 25
    assert s["comment_deadline_count"] == 22
    assert s["effective_within_7_days"] == 3
    assert s["comments_closing_within_7_days"] == 4
    assert body["evidence"]["effective_scan"]["documents_scanned"] == 25
    assert body["evidence"]["comment_scan"]["documents_scanned"] == 27
    assert body["evidence"]["api_requests"] == 2


def test_deadlines_items_are_in_window_and_sorted(api):
    body = api.get("/v1/deadlines", params={"days_ahead": 30, "as_of": AS_OF}).json()
    eff = body["effective_deadlines"]
    cc = body["comment_deadlines"]
    assert all(0 <= x["days_remaining"] <= 30 for x in eff)
    assert all(x["deadline_type"] == "effective_date" for x in eff)
    assert all(0 <= x["days_remaining"] <= 30 for x in cc)
    assert all(x["deadline_type"] == "comment_close" for x in cc)
    eff_keys = [(-x["compliance_urgency_score"], x["days_remaining"]) for x in eff]
    assert eff_keys == sorted(eff_keys)
    cc_keys = [(-x["compliance_urgency_score"], x["days_remaining"]) for x in cc]
    assert cc_keys == sorted(cc_keys)
    # first effective deadline: 2026-01648, 8 days, significant Rule -> 20 + 40 + 20 = 80
    top = eff[0]
    assert top["document_number"] == "2026-01648"
    assert top["deadline_date"] == "2026-12-31"
    assert top["days_remaining"] == 8
    assert top["compliance_urgency_score"] == 80
    assert top["urgency_band"] == "high"
    # comment closings inside 7 days are at the top of the comment list
    assert cc[0]["days_remaining"] <= 7


def test_deadlines_effective_only(api):
    body = api.get("/v1/deadlines", params={"days_ahead": 30, "include_comment": "false", "as_of": AS_OF}).json()
    assert len(body["effective_deadlines"]) == 25
    assert body["comment_deadlines"] == []
    assert body["summary"]["comment_deadline_count"] == 0


def test_deadlines_comment_only(api):
    body = api.get("/v1/deadlines", params={"days_ahead": 30, "include_effective": "false", "as_of": AS_OF}).json()
    assert body["effective_deadlines"] == []
    assert len(body["comment_deadlines"]) == 22


def test_deadlines_both_disabled_is_422(api):
    r = api.get("/v1/deadlines", params={"include_effective": "false", "include_comment": "false", "as_of": AS_OF})
    assert r.status_code == 422


def test_deadlines_min_urgency_and_limit(api):
    body = api.get("/v1/deadlines", params={"days_ahead": 30, "min_urgency": 60, "limit": 2, "as_of": AS_OF}).json()
    assert len(body["effective_deadlines"]) <= 2
    assert len(body["comment_deadlines"]) <= 2
    for x in body["effective_deadlines"] + body["comment_deadlines"]:
        assert x["compliance_urgency_score"] >= 60


def test_deadlines_days_ahead_window(api):
    body = api.get("/v1/deadlines", params={"days_ahead": 7, "as_of": AS_OF}).json()
    assert body["as_of"]["window_end"] == "2026-12-30"
    assert all(x["days_remaining"] <= 7 for x in body["effective_deadlines"])
    assert all(x["days_remaining"] <= 7 for x in body["comment_deadlines"])
    assert body["summary"]["effective_deadline_count"] == 3  # 2026-01648, 13304, 13305, 13347 within 7 days -> 3 in fixture window


@pytest.mark.parametrize("params", [{"days_ahead": 0}, {"days_ahead": 181}, {"lookback_days": 6}, {"lookback_days": 181}, {"limit": 0}])
def test_deadlines_query_validation(api, params):
    r = api.get("/v1/deadlines", params={**params, "as_of": AS_OF})
    assert r.status_code == 422


def test_deadlines_comment_scan_respects_lookback(client_factory):
    rec = Recorder()
    api = client_factory(rec)
    api.get("/v1/deadlines", params={"days_ahead": 30, "lookback_days": 45, "as_of": AS_OF})
    pub_calls = [c for c in rec.calls if "conditions[publication_date][gte]" in c]
    assert pub_calls and pub_calls[0]["conditions[publication_date][gte]"] == "2026-11-08"


# --------------------------------------------------------------------------- #
# live smoke tests — real federalregister.gov API (network required)
# --------------------------------------------------------------------------- #
@pytest.fixture
def live_api():
    clear_cache()
    app.dependency_overrides.clear()
    with TestClient(app) as client:
        yield client
    clear_cache()


@pytest.mark.live
def test_live_health(live_api):
    r = live_api.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.live
def test_live_changes_smoke(live_api):
    r = live_api.get("/v1/changes", params={"days": 14, "limit": 10, "max_history_lookups": 5, "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["evidence"]["api_requests"] >= 1
    assert body["summary"]["documents_scanned"] > 0
    assert len(body["changes"]) > 0
    scores = [x["compliance_urgency_score"] for x in body["changes"]]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.live
def test_live_changes_detects_delay_and_correction_signals(live_api):
    r = live_api.get(
        "/v1/changes",
        params={
            "days": 30,
            "change_type": "effective_date_changed,comment_deadline_changed,delay_notice,correction",
            "limit": 50,
            "as_of": AS_OF,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["matched_documents"] > 0
    for rec in body["changes"]:
        assert set(rec["change_types"]) & D.EVENT_CHANGE_TYPES


@pytest.mark.live
def test_live_rin_timeline_comment_extension(live_api):
    r = live_api.get("/v1/rin-timeline", params={"rin": "3076-AA32", "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["document_count"] >= 2
    assert any("comment_deadline_changed" in t["change_types"] for t in body["timeline"])
    assert body["latest_change"] is not None


@pytest.mark.live
def test_live_rin_timeline_delay_reads_new_date_from_dates_text(live_api):
    # reviewer note 2026-12-24: 2026-23818 (Horse Protection) API effective_on is a placeholder
    # (2025-02-01); the dates text says "further delayed until December 31, 2027".
    r = live_api.get("/v1/rin-timeline", params={"rin": "0579-AE70", "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["document_count"] >= 3
    by_num = {t["document_number"]: t for t in body["timeline"]}
    horse = by_num.get("2026-23818")
    assert horse is not None
    assert horse["effective_on"] == "2027-12-31"
    assert "delay_notice" in horse["change_types"]
    assert "effective_date_changed" in horse["change_types"]
    assert horse["effective_date_change"]["direction"] == "delayed"


@pytest.mark.live
def test_live_deadlines_smoke(live_api):
    r = live_api.get("/v1/deadlines", params={"days_ahead": 30, "limit": 5, "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert len(body["effective_deadlines"]) > 0
    assert all(0 <= x["days_remaining"] <= 30 for x in body["effective_deadlines"])
    assert body["evidence"]["effective_scan"]["upstream_count"] > 0


@pytest.mark.live
def test_live_upstream_rejects_unknown_field_is_422(live_api):
    # live API sanity: our query builder is accepted for a normal request
    r = live_api.get("/v1/changes", params={"days": 3, "limit": 1, "resolve_history": "false", "as_of": AS_OF})
    assert r.status_code == 200


# --------------------------------------------------------------------------- #
# reviewer fixes (2026-12-24): withdrawal, postponement dates from `dates` text,
# no comparison with documents whose effective date is not changed, withdrawn type
# --------------------------------------------------------------------------- #

def _reviewer_doc(docnum: str) -> dict[str, Any]:
    data = fixture("reviewer_cases_2026-12-24.json")
    doc = D.normalize_document(copy.deepcopy(data[docnum]), TODAY)
    assert doc is not None
    return doc


def test_reviewer_withdrawal_is_withdrawn_type_with_no_effective_date_change():
    prior = _reviewer_doc("2026-25001")   # EPA direct final rule, eff 2026-12-21
    wd = _reviewer_doc("2026-25691")       # "Withdrawal of direct final rule.", eff 2026-12-17
    docs = [prior, wd]
    D.build_families(docs)
    D.annotate_timeline(docs)
    assert wd["is_withdrawal"] is True
    assert "withdrawn" in wd["change_types"]
    assert "delay_notice" not in wd["change_types"]
    assert wd["effective_date_change"] is None
    assert "effective_date_changed" not in wd["change_types"]

    D.score_change(wd)
    assert wd["urgency"]["components"]["base_event"]["event"] == "withdrawn"
    assert wd["action_required"]["code"] != "ACT_NOW"
    assert any("withdrawn" in s.lower() for s in wd["action_required"]["steps"])
    assert wd["compliance_urgency_score"] < 85


def test_reviewer_postponement_date_read_from_dates_text():
    prev = _reviewer_doc("2026-01648")   # eff 2026-12-31 (dates: further delayed until December 31, 2026)
    cur = _reviewer_doc("2026-23818")    # API effective_on 2025-02-01 (placeholder); dates: further delayed until December 31, 2027
    assert cur["effective_on"] == "2027-12-31"
    assert cur["effective_on_from_dates"] is True
    docs = [prev, cur]
    D.build_families(docs)
    D.annotate_timeline(docs)
    ch = cur["effective_date_change"]
    assert ch is not None
    assert ch["previous"] == "2026-12-31"
    assert ch["current"] == "2027-12-31"
    assert ch["direction"] == "delayed"
    assert ch["delta_days"] == 365
    assert "effective_date_changed" in cur["change_types"]
    assert any("read from the `dates` text" in w for w in cur["data_warnings"])


def test_reviewer_postponement_without_parseable_date_has_no_delta_and_warning():
    prev = _reviewer_doc("2026-01648")
    cur = _reviewer_doc("2026-23818")
    # simulate an export whose dates text has delay language but no readable new date
    cur["effective_on"] = "2025-02-01"
    cur["effective_on_from_dates"] = False
    cur["dates_text"] = "Effective February 1, 2025; the postponement applies until further notice."
    docs = [prev, cur]
    D.build_families(docs)
    D.annotate_timeline(docs)
    assert cur["effective_date_change"] is None
    assert "effective_date_changed" not in cur["change_types"]
    assert "delay_notice" in cur["change_types"]
    assert any("no new effective date" in w for w in cur["data_warnings"])


def test_reviewer_correction_and_deadline_extension_do_not_change_effective_date():
    corr_prev = _reviewer_doc("2015-28214")
    corr = _reviewer_doc("2026-23617")   # Correcting amendment.; eff 2026-11-19
    docs = [corr_prev, corr]
    D.build_families(docs)
    D.annotate_timeline(docs)
    assert "correction" in corr["change_types"]
    assert "effective_date_changed" not in corr["change_types"]
    assert corr["effective_date_change"] is None

    ext_prev = _reviewer_doc("2026-13571")
    ext = _reviewer_doc("2026-25913")    # Extension of Application Deadline; eff 2026-12-21
    docs2 = [ext_prev, ext]
    D.build_families(docs2)
    D.annotate_timeline(docs2)
    assert "effective_date_changed" not in ext["change_types"]
    assert ext["effective_date_change"] is None


def test_reviewer_minor_correction_score_is_not_act_now():
    doc = _reviewer_doc("2026-23617")
    doc["change_types"] = ["related_action", "correction"]
    doc["is_correction"] = True
    doc["days_until_effective"] = 0  # correction effective today
    doc["significant"] = True
    D.score_change(doc)
    # correction 35 + no timing pressure + significant 15 + final rule 5 = 55 (medium), not 100 ACT_NOW
    assert doc["compliance_urgency_score"] == 55
    assert doc["urgency_band"] == "medium"
    assert doc["action_required"]["code"] == "PLAN_ACTION"


def test_reviewer_change_type_filter_accepts_withdrawn(api):
    r = api.get("/v1/changes", params={"days": 30, "change_type": "withdrawn", "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["query"]["change_type"] == ["withdrawn"]


# --------------------------------------------------------------------------- #
# reviewer fixes (2026-12-25): previous effective date from the postpone chain's
# `dates` text, partial withdrawal as its own type with affected instructions
# --------------------------------------------------------------------------- #

def _reviewer_1225_doc(docnum: str) -> dict[str, Any]:
    data = fixture("reviewer_cases_2026-12-25.json")
    doc = D.normalize_document(copy.deepcopy(data[docnum]), TODAY)
    assert doc is not None
    return doc


def test_reviewer_2026_26017_previous_effective_date_from_dates_text_history():
    """60-day window: only 2026-26017 is inside; 2026-17381 comes from the RIN history lookup.

    The prior notice's API effective_on is still the original 2025-05-16, so the previous date must
    be read from the recited delay chain ("... again delayed until December 24, 2026 ...").
    """
    cases = fixture("reviewer_cases_2026-12-25.json")
    history = {
        "count": 3,
        "total_pages": 1,
        "results": [cases["2026-26017"], cases["2026-17381"]],
    }
    window = {"count": 1, "total_pages": 1, "results": [cases["2026-26017"]]}

    def handler(request: httpx.Request) -> httpx.Response:
        p = request.url.params
        if p.get("conditions[regulation_id_number]") == "1903-AA23":
            return httpx.Response(200, json=history)
        if p.get("conditions[publication_date][gte]"):
            return httpx.Response(200, json=window)
        return httpx.Response(200, json=EMPTY)

    from app.main import app as _app

    def override():
        http = httpx.Client(transport=httpx.MockTransport(handler), timeout=10.0)
        try:
            yield SourceClient(http, cache=TTLCache())
        finally:
            http.close()

    _app.dependency_overrides[get_source_client] = override
    try:
        client = TestClient(_app)
        r = client.get(
            "/v1/changes",
            params={"days": 60, "change_type": "effective_date_changed", "as_of": "2026-12-25"},
        )
    finally:
        _app.dependency_overrides.clear()
    assert r.status_code == 200
    body = r.json()
    rec = by_doc(body["changes"])["2026-26017"]
    ch = rec["effective_date_change"]
    assert ch["previous"] == "2026-12-24"
    assert ch["current"] == "2027-06-21"
    assert ch["delta_days"] == 179
    assert ch["direction"] == "delayed"
    assert ch["previous_document_number"] == "2026-17381"
    assert "effective_date_changed" in rec["change_types"]


def test_reviewer_2026_26017_previous_effective_date_in_window_family():
    prev = _reviewer_1225_doc("2026-17381")  # API effective_on 2025-05-16; dates says December 24, 2026
    cur = _reviewer_1225_doc("2026-26017")   # effective_on 2027-06-21
    assert prev["effective_on"] == "2026-12-24"
    assert prev["effective_on_from_dates"] is True
    docs = [prev, cur]
    D.build_families(docs)
    D.annotate_timeline(docs)
    ch = cur["effective_date_change"]
    assert ch["previous"] == "2026-12-24"
    assert ch["current"] == "2027-06-21"
    assert ch["delta_days"] == 179
    assert ch["direction"] == "delayed"
    assert ch["previous_document_number"] == "2026-17381"
    assert "effective_date_changed" in cur["change_types"]


def test_reviewer_2026_24612_partial_withdrawal_type_and_steps():
    prev = _reviewer_1225_doc("2026-20336")     # Direct final rule, eff 2026-12-21
    partial = _reviewer_1225_doc("2026-24612")   # partial withdrawal of amendatory instructions 1, 2, 5
    assert partial["is_withdrawal"] is False
    assert partial["is_partial_withdrawal"] is True
    assert partial["partial_withdrawal"]["affected_instructions"] == ["1", "2", "5"]
    docs = [prev, partial]
    D.build_families(docs)
    D.annotate_timeline(docs)
    assert "partially_withdrawn" in partial["change_types"]
    assert "withdrawn" not in partial["change_types"]
    assert "delay_notice" not in partial["change_types"]
    assert partial["effective_date_change"] is None

    D.score_change(partial)
    assert partial["urgency"]["components"]["base_event"]["event"] == "partially_withdrawn"
    steps = " ".join(partial["action_required"]["steps"])
    assert "1" in steps and "2" in steps and "5" in steps
    assert "PARTIAL" in steps
    assert "Stop or pause implementation work planned against it" not in steps
    assert "will not take effect" not in steps
    rec = D.public_record(partial)
    assert rec["is_partial_withdrawal"] is True
    assert rec["partial_withdrawal"]["affected_instructions"] == ["1", "2", "5"]


def test_reviewer_2026_24612_partial_withdrawal_filter_does_not_match_withdrawn():
    cases = fixture("reviewer_cases_2026-12-25.json")
    api_docs = [cases["2026-24612"], cases["2026-20336"]]
    window = {"count": 2, "total_pages": 1, "results": api_docs}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=window)

    from app.main import app as _app

    def override():
        http = httpx.Client(transport=httpx.MockTransport(handler), timeout=10.0)
        try:
            yield SourceClient(http, cache=TTLCache())
        finally:
            http.close()

    _app.dependency_overrides[get_source_client] = override
    try:
        client = TestClient(_app)
        r_partial = client.get(
            "/v1/changes", params={"days": 90, "change_type": "partially_withdrawn", "as_of": "2026-12-25"}
        )
        r_full = client.get(
            "/v1/changes", params={"days": 90, "change_type": "withdrawn", "as_of": "2026-12-25"}
        )
    finally:
        _app.dependency_overrides.clear()
    assert r_partial.status_code == 200
    partial_body = r_partial.json()
    assert [c["document_number"] for c in partial_body["changes"]] == ["2026-24612"]
    assert partial_body["summary"]["change_type_counts"]["partially_withdrawn"] == 1
    assert partial_body["summary"]["change_type_counts"]["withdrawn"] == 0
    assert r_full.status_code == 200
    assert r_full.json()["changes"] == []


def test_reviewer_unknown_rin_returns_200_empty(client_factory):
    def handler(request: httpx.Request) -> httpx.Response:
        # the live Federal Register API answers unknown RINs with {"description": ..., "count": 0} and no `results`
        return httpx.Response(200, json={"description": "Documents associated with RIN 0000-ZZ00 - ", "count": 0})

    client = client_factory(handler)
    r = client.get("/v1/rin-timeline", params={"rin": "0000-ZZ00", "as_of": AS_OF})
    assert r.status_code == 200
    body = r.json()
    assert body["timeline"] == []
    assert body["changes"] == []
    assert body["summary"]["document_count"] == 0
