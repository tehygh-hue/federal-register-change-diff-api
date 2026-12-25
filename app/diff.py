"""Federal Register change-diff logic: normalization, rulemaking families, timeline
diffs, deadline radar, and the deterministic compliance-urgency scoring model.

Everything in this module is pure (no I/O except through a ``SourceClient`` passed in),
so the scoring and diff rules can be unit-tested against captured Federal Register
responses.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .sources import FR_FIELDS, HISTORY_FIELDS, SourceClient

# --------------------------------------------------------------------------- #
# constants
# --------------------------------------------------------------------------- #

FR_API = "https://www.federalregister.gov/api/v1/documents.json"
PAGE_SIZE = 100

# Federal Register API document type codes -> display name / accepted filter tokens.
TYPE_CODES: dict[str, str] = {
    "rule": "RULE",
    "rules": "RULE",
    "final rule": "RULE",
    "final rules": "RULE",
    "prorule": "PRORULE",
    "proposed rule": "PRORULE",
    "proposed rules": "PRORULE",
    "proposed_rule": "PRORULE",
    "notice": "NOTICE",
    "notices": "NOTICE",
    "presdoc": "PRESDOC",
    "presidential document": "PRESDOC",
    "presidential documents": "PRESDOC",
    "presidential_document": "PRESDOC",
    "executive order": "PRESDOC",
}
ALLOWED_TYPE_CODES = {"RULE", "PRORULE", "NOTICE", "PRESDOC"}
TYPE_CODE_TO_DISPLAY = {
    "RULE": "Rule",
    "PRORULE": "Proposed Rule",
    "NOTICE": "Notice",
    "PRESDOC": "Presidential Document",
}

CHANGE_TYPES: tuple[str, ...] = (
    "new",
    "related_action",
    "effective_date_changed",
    "comment_deadline_changed",
    "delay_notice",
    "withdrawn",
    "partially_withdrawn",
    "correction",
)
EVENT_CHANGE_TYPES = {
    "effective_date_changed",
    "comment_deadline_changed",
    "delay_notice",
    "withdrawn",
    "partially_withdrawn",
    "correction",
}
STRONG_DELAY_TERMS = {"delay", "postpone", "stay", "suspend", "withdraw", "rescind", "vacatur", "defer", "toll"}
SOFT_DELAY_TERMS = {"extension", "reopen"}
_DELAY_CONTEXT_RE = re.compile(
    r"(comment period|comment date|comments? due|deadline|effective date|compliance date|effective period|comment)",
    re.I,
)

# Timing-change signals looked for in title + action + abstract + dates text.
DELAY_SIGNALS: list[tuple[str, re.Pattern[str]]] = [
    ("delay", re.compile(r"\bdelay(?:s|ed|ing)?\b", re.I)),
    ("postpone", re.compile(r"\bpostpon(?:e|es|ed|ing|ement)\b", re.I)),
    ("extension", re.compile(r"\bexten(?:d|ds|ded|ding|sion|sions)\b", re.I)),
    ("stay", re.compile(r"\bstay(?:s|ed)?\b", re.I)),
    ("suspend", re.compile(r"\bsuspend(?:s|ed|ing|sion|sions)?\b", re.I)),
    ("withdraw", re.compile(r"\bwithdraw(?:s|n|al|als)?\b", re.I)),
    ("rescind", re.compile(r"\brescind(?:s|ed|ing|sion)?\b", re.I)),
    ("vacatur", re.compile(r"\bvacat(?:e|ed|es|ing|ur)?\b", re.I)),
    ("reopen", re.compile(r"\breopen(?:s|ed|ing)?\b", re.I)),
    ("defer", re.compile(r"\bdefer(?:s|red|ring|ral)?\b", re.I)),
    ("toll", re.compile(r"\btoll(?:s|ed|ing)?\b", re.I)),
]

# ---- compliance_urgency_score (v1.0) constants ----------------------------- #
# score = min(100, base_event + timing_pressure + scope_boost)

EVENT_POINTS: dict[str, int] = {
    "effective_date_accelerated": 50,
    "effective_date_delayed": 45,
    "comment_deadline_shortened": 55,
    "comment_deadline_extended": 30,
    "delay_notice": 45,
    "withdrawn": 35,
    "partially_withdrawn": 30,
    "correction": 35,
    "new": 20,
    "related_action": 15,
}

# (min_days, max_days, points)
TIMING_EFFECTIVE: list[tuple[int, int, int]] = [
    (0, 7, 50),
    (8, 14, 40),
    (15, 30, 28),
    (31, 60, 15),
    (61, 90, 8),
]
TIMING_EFFECTIVE_IN_EFFECT = 20
TIMING_COMMENT: list[tuple[int, int, int]] = [
    (0, 3, 45),
    (4, 7, 35),
    (8, 14, 22),
    (15, 30, 12),
    (31, 60, 5),
]
SIGNIFICANT_POINTS = 15
RULE_POINTS = 5
SCOPE_CAP = 20

# Deadline radar base points (the same timing + scope components are added on top).
DEADLINE_BASE_EFFECTIVE = 20
DEADLINE_BASE_COMMENT = 20

# Band thresholds (lower bound, inclusive).
BAND_CRITICAL = 85
BAND_HIGH = 60
BAND_MEDIUM = 40
BAND_LOW = 20

BANDS: tuple[str, ...] = ("critical", "high", "medium", "low", "informational")

ACTION_BY_BAND: dict[str, tuple[str, str]] = {
    "critical": ("ACT_NOW", "P0"),
    "high": ("REVIEW_NOW", "P1"),
    "medium": ("PLAN_ACTION", "P2"),
    "low": ("MONITOR", "P3"),
    "informational": ("INFORMATIONAL", "P4"),
}

SCORING_MODEL: dict[str, Any] = {
    "formula": "compliance_urgency_score = min(100, base_event + timing_pressure + scope_boost)",
    "event_points": EVENT_POINTS,
    "timing_effective_days_remaining": {
        "in_effect_or_passed": TIMING_EFFECTIVE_IN_EFFECT,
        "0-7": 50,
        "8-14": 40,
        "15-30": 28,
        "31-60": 15,
        "61-90": 8,
        "90+": 0,
    },
    "timing_comment_days_remaining": {
        "0-3": 45,
        "4-7": 35,
        "8-14": 22,
        "15-30": 12,
        "31-60": 5,
        "60+": 0,
    },
    "scope_boost": {
        "significant_eo_12866": SIGNIFICANT_POINTS,
        "final_rule_RULE": RULE_POINTS,
        "cap": SCOPE_CAP,
    },
    "deadline_radar_base": {"effective_date": DEADLINE_BASE_EFFECTIVE, "comment_close": DEADLINE_BASE_COMMENT},
    "bands": "critical 85-100 · high 60-84 · medium 40-59 · low 20-39 · informational 0-19",
    "actions": "critical ACT_NOW · high REVIEW_NOW · medium PLAN_ACTION · low MONITOR · informational INFORMATIONAL",
}

_WS_RE = re.compile(r"\s+")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RIN_RE = re.compile(r"^\d{4}-[A-Z]{2}\d{2}$")
_DOCKET_PREFIX_RE = re.compile(r"^(?:[a-z]+\s+)?dockets?\s*(?:no\.?|nos\.?|number)?\s*", re.I)


class InputError(ValueError):
    """Bad caller input discovered after Pydantic/FastAPI validation."""


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return _WS_RE.sub(" ", str(value)).strip()


def parse_date(value: Any) -> date | None:
    raw = clean_text(value)
    if len(raw) < 10:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def is_iso_date(value: Any) -> bool:
    return bool(_DATE_RE.match(clean_text(value)))


def diff_days(later: str, earlier: str) -> int:
    a = parse_date(later)
    b = parse_date(earlier)
    if a is None or b is None:
        return 0
    return (a - b).days


def format_cfr_reference(ref: dict[str, Any]) -> str:
    title = clean_text(ref.get("title"))
    part = clean_text(ref.get("part"))
    chapter = clean_text(ref.get("chapter"))
    if not title and not part:
        return ""
    if part:
        text = f"{title} CFR {part}" if title else f"CFR {part}"
    else:
        text = f"{title} CFR"
    if chapter:
        text += f" ch. {chapter}"
    return text


def normalize_docket_id(value: Any) -> str:
    """`Docket No. PHMSA-2019-0091` -> `phmsa-2019-0091` (case/prefix-insensitive)."""
    text = clean_text(value).lower().strip()
    text = _DOCKET_PREFIX_RE.sub("", text).strip(" .:,-")
    return text


def pick_primary_docket(docket_ids: list[str]) -> str:
    """Prefer a real docket over auxiliary identifiers (Project Identifier, AD numbers…)."""
    for d in docket_ids:
        if "docket" in d.lower():
            return d
    return docket_ids[0] if docket_ids else ""


def extract_document_number(value: Any) -> str:
    """`https://www.federalregister.gov/api/v1/documents/2026-23555` -> `2026-23555`."""
    raw = clean_text(value)
    if not raw:
        return ""
    return raw.rstrip("/").split("/")[-1]


def detect_delay_signals(text: str) -> list[str]:
    found: list[str] = []
    for label, rx in DELAY_SIGNALS:
        if rx.search(text) and label not in found:
            found.append(label)
    return found


_WITHDRAWAL_ACTION_RE = re.compile(r"\bwithdraw(?:al|s|n)?\b", re.I)
_MONTHS: dict[str, int] = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
_DATE_EXPR = r"(?:[A-Z][a-z]+\.?\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})"
_DELAY_UNTIL_RE = re.compile(
    r"\b(?:delay(?:ed|s)?|postpon(?:e|es|ed|ing|ement)|defer(?:red|s)?|stay(?:ed|s)?|suspend(?:ed|s)?|extend(?:ed|s)?|extended)\b"
    r"[^.;]{0,160}?\b(?:until|to|through)\s+(?:at least\s+)?(" + _DATE_EXPR + r")",
    re.IGNORECASE,
)
_EFFECTIVE_DATE_CONTEXT_RE = re.compile(r"\beffective\s+date\b|\beffective\s+period\b|\bcompliance\s+date\b", re.I)
_DATE_CHANGE_VERB_RE = re.compile(
    r"\b(?:delay\w*|postpon\w*|extend\w*|extension|stay\w*|suspend\w*|defer\w*|toll\w*|accelerat\w*|advanc\w*|chang\w*|revis\w*|modif\w*)\b",
    re.I,
)
_COMMENT_CONTEXT_RE = re.compile(r"\bcomment(?:s)?\b", re.I)
_COMMENT_CHANGE_RE = re.compile(
    r"\b(?:exten\w*|extension|reopen\w*|delay\w*|postpon\w*|shorten\w*|chang\w*|revis\w*|modif\w*|deadline|period|due)\b",
    re.I,
)


def parse_month_date(expr: str) -> str:
    """`December 31, 2027` / `2027-12-31` / `12/31/2027` -> `2027-12-31` ('' when unparseable)."""
    raw = clean_text(expr).replace(".", " ")
    m = re.match(r"^([A-Za-z]+)\s+(\d{1,2}),?\s*(\d{4})$", raw)
    if m:
        month = _MONTHS.get(m.group(1).lower())
        if month:
            try:
                return date(int(m.group(3)), month, int(m.group(2))).isoformat()
            except ValueError:
                return ""
    try:
        return date.fromisoformat(raw[:10]).isoformat()
    except ValueError:
        pass
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", raw)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()
        except ValueError:
            return ""
    return ""


def _delayed_until_dates(dates_text: str) -> list[str]:
    """All parseable `delayed until <date>` dates in chronological (text) order."""
    text = clean_text(dates_text)
    if not text or not re.search(r"\beffective\b", text, re.I):
        return []
    out: list[str] = []
    for m in _DELAY_UNTIL_RE.finditer(text):
        window = text[max(0, m.start() - 60): m.end()]
        if "comment" in window.lower() and "effective" not in window.lower():
            continue
        parsed = parse_month_date(m.group(1))
        if parsed:
            out.append(parsed)
    return out


def parse_delayed_until_date(dates_text: str) -> str:
    """Read the NEW effective date from a postponement's `dates` text (the last `delayed until <date>`).

    Only applied when the text talks about an effective date, so a comment-period extension
    ("comments extended until ...") is never mistaken for an effective-date change.
    """
    candidates = _delayed_until_dates(dates_text)
    return candidates[-1] if candidates else ""


def parse_previous_delayed_until_date(dates_text: str) -> str:
    """Read the PREVIOUS effective date from a postponement's `dates` text.

    A delay notice often recites the whole chain ("... again delayed until December 24, 2026 ... is
    further delayed until June 21, 2027"). The second-to-last date in that chain is the date the
    current notice replaces; the Federal Register API `effective_on` on the earlier notice is often
    still the original 2025 date, so it cannot be used as the previous effective date.
    """
    candidates = _delayed_until_dates(dates_text)
    if len(candidates) >= 2:
        return candidates[-2]
    return ""


_PARTIAL_WITHDRAWAL_RE = re.compile(
    r"\bpartial(?:ly)?\s+withdraw(?:al|s|n)?\b|\bamendatory instructions?\b[^.;]{0,160}\b(?:are|is)\s+withdrawn\b",
    re.I,
)
_AMENDATORY_RE = re.compile(r"amendatory instructions?\s+([0-9][0-9,\s]*(?:and\s+\d+)?)", re.I)


def is_partial_withdrawal_doc(doc: dict[str, Any]) -> bool:
    """A partial withdrawal: only some amendatory instructions are withdrawn, the rest of the rule stands."""
    text = " ".join([
        clean_text(doc.get("action")),
        clean_text(doc.get("title")),
        clean_text(doc.get("dates_text") or doc.get("dates")),
    ])
    return bool(_PARTIAL_WITHDRAWAL_RE.search(text))


def partial_withdrawal_details(doc: dict[str, Any]) -> dict[str, Any] | None:
    """Structured scope for a partial withdrawal: which amendatory instructions are withdrawn."""
    if not is_partial_withdrawal_doc(doc):
        return None
    text = " ".join([
        clean_text(doc.get("action")),
        clean_text(doc.get("dates_text") or doc.get("dates")),
    ])
    m = _AMENDATORY_RE.search(text)
    nums = re.findall(r"\d+", m.group(1)) if m else []
    affected = [f"amendatory instruction {n}" for n in nums]
    if nums:
        joined = nums[0] if len(nums) == 1 else ", ".join(nums[:-1]) + " and " + nums[-1]
        statement = (
            f"Partial withdrawal: only amendatory instructions {joined} are withdrawn. The rest of the rule is not "
            "withdrawn and the agency confirms the effective date for the remaining provisions."
        )
    else:
        statement = (
            "Partial withdrawal: only part of the rule is withdrawn. The rest of the rule is not withdrawn — "
            "the agency confirms the effective date for the remaining provisions."
        )
    return {
        "scope": "partial",
        "affected_instructions": nums,
        "affected_parts": affected,
        "statement": statement,
        "source_text": clean_text(doc.get("dates_text") or doc.get("dates") or ""),
    }


def is_withdrawal_doc(doc: dict[str, Any]) -> bool:
    """Full withdrawal of a rule (direct/indirect final rule): the rule will NOT take effect."""
    if is_partial_withdrawal_doc(doc):
        return False
    return bool(_WITHDRAWAL_ACTION_RE.search(doc.get("action") or ""))

def changes_effective_date(doc: dict[str, Any]) -> bool:
    """Does this document actually change an earlier document's effective date?

    Only delay / postponement / stay / suspension / acceleration / "change of effective date"
    language counts. A correction's or deadline-extension's own effective_on is NOT a change to
    the earlier rule's effective date.
    """
    if is_withdrawal_doc(doc) or is_partial_withdrawal_doc(doc):
        return False
    if doc.get("effective_on_from_dates"):
        return True
    action = doc.get("action") or ""
    title = doc.get("title") or ""
    dates_text = doc.get("dates_text") or ""
    text = " ".join([action, title, dates_text])
    if _EFFECTIVE_DATE_CONTEXT_RE.search(text) and _DATE_CHANGE_VERB_RE.search(text):
        return True
    if re.search(r"\b(?:delay(?:ed)?|postpon(?:e|ed|ement)|(?:further\s+)?delayed)\s+until\b", text, re.I):
        return True
    delay_terms = doc.get("delay_signal_terms") or []
    if any(t in ("delay", "postpone", "stay", "suspend", "defer", "toll") for t in delay_terms) and parse_delayed_until_date(dates_text):
        return True
    return False


def changes_comment_deadline(doc: dict[str, Any]) -> bool:
    """Does this document actually change a comment deadline (extension/reopening/shortening)?"""
    text = " ".join([doc.get("action") or "", doc.get("title") or "", doc.get("dates_text") or ""])
    return bool(_COMMENT_CONTEXT_RE.search(text) and _COMMENT_CHANGE_RE.search(text))


_CORRECTION_END_RE = re.compile(r"(?:^|[;:\-\u2013\u2014]\s*|\s)corrections?\.?\s*$", re.I)
_CORRECTION_START_RE = re.compile(r"^\s*corrections?\b", re.I)


def detect_correction(correction_of: str, title: str, action: str) -> bool:
    """A correction document: `correction_of` is set, or the action/title ends with \"Correction\"."""
    if correction_of:
        return True
    for text in (action, title):
        raw = clean_text(text)
        if raw and (_CORRECTION_END_RE.search(raw) or _CORRECTION_START_RE.search(raw)):
            return True
    return False


def type_code_for(raw_type: Any) -> str:
    key = clean_text(raw_type).lower()
    return TYPE_CODES.get(key, "")


def normalize_type_filters(values: list[str] | None) -> list[str]:
    """Validate/normalize `document_type` tokens -> list of FR type codes (may be empty = all)."""
    if not values:
        return ["RULE", "PRORULE"]
    out: list[str] = []
    for token in values:
        key = token.strip().lower()
        if not key:
            continue
        if key == "all":
            return []
        code = TYPE_CODES.get(key)
        if not code:
            raise InputError(
                f"Unsupported document_type `{token}`. Use a comma-separated list of "
                "RULE, PRORULE, NOTICE, PRESDOC or ALL."
            )
        if code not in out:
            out.append(code)
    if not out:
        raise InputError("document_type must contain at least one of RULE, PRORULE, NOTICE, PRESDOC or ALL.")
    return out


def normalize_change_type_filters(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for token in values:
        key = token.strip().lower()
        if not key:
            continue
        if key not in CHANGE_TYPES:
            raise InputError(
                f"Unsupported change_type `{token}`. Use a comma-separated list of: {', '.join(CHANGE_TYPES)}."
            )
        if key not in out:
            out.append(key)
    return out


# --------------------------------------------------------------------------- #
# normalization
# --------------------------------------------------------------------------- #
def normalize_document(raw: dict[str, Any], today: date) -> dict[str, Any] | None:
    """Turn one raw Federal Register API document into the normalized internal record."""
    if not isinstance(raw, dict):
        return None
    docnum = clean_text(raw.get("document_number"))
    title = clean_text(raw.get("title"))
    if not docnum or not title:
        return None

    agencies: list[dict[str, str]] = []
    agency_names: list[str] = []
    agency_slugs: list[str] = []
    for a in raw.get("agencies") or []:
        if not isinstance(a, dict):
            continue
        name = clean_text(a.get("name")) or clean_text(a.get("raw_name"))
        slug = clean_text(a.get("slug"))
        if name and name not in agency_names:
            agency_names.append(name)
        if slug and slug not in agency_slugs:
            agency_slugs.append(slug)
        if name and slug:
            agencies.append({"name": name, "slug": slug})
        elif name:
            agencies.append({"name": name, "slug": ""})

    docket_ids: list[str] = []
    for d in raw.get("docket_ids") or []:
        s = clean_text(d)
        if s and s not in docket_ids:
            docket_ids.append(s)

    rin_ids: list[str] = []
    for r in raw.get("regulation_id_numbers") or []:
        s = clean_text(r).upper()
        if s and s not in rin_ids:
            rin_ids.append(s)

    cfr_references: list[str] = []
    for ref in raw.get("cfr_references") or []:
        if not isinstance(ref, dict):
            continue
        s = format_cfr_reference(ref)
        if s and s not in cfr_references:
            cfr_references.append(s)

    topics: list[str] = []
    for t in raw.get("topics") or []:
        s = clean_text(t)
        if s and s not in topics:
            topics.append(s)

    publication_date = clean_text(raw.get("publication_date"))
    correction_of = extract_document_number(raw.get("correction_of"))
    action_text = clean_text(raw.get("action"))
    dates_text = clean_text(raw.get("dates"))
    effective_on = clean_text(raw.get("effective_on"))
    comments_close_on = clean_text(raw.get("comments_close_on"))
    if not is_iso_date(effective_on):
        effective_on = ""
    if not is_iso_date(comments_close_on):
        comments_close_on = ""

    title_action_text = " ".join([title, action_text])
    delay_signal_terms = detect_delay_signals(title_action_text)
    is_correction = detect_correction(correction_of, title, action_text)
    partial_withdrawal = partial_withdrawal_details({"action": action_text, "title": title, "dates_text": dates_text})
    is_partial_withdrawal = partial_withdrawal is not None
    is_withdrawal = (not is_partial_withdrawal) and bool(_WITHDRAWAL_ACTION_RE.search(action_text))
    effective_on_from_dates = False
    if not is_withdrawal and not is_partial_withdrawal:
        delayed_until = parse_delayed_until_date(dates_text)
        if delayed_until and any(t in ("delay", "postpone", "stay", "suspend", "defer", "toll") for t in delay_signal_terms):
            # Postponement notices often carry a placeholder effective_on in the API;
            # the real new date is in the `dates` text ("further delayed until December 31, 2027").
            if delayed_until != effective_on:
                effective_on = delayed_until
                effective_on_from_dates = True

    eff_d = parse_date(effective_on)
    cc_d = parse_date(comments_close_on)

    if eff_d is not None:
        days_until_effective: int | None = (eff_d - today).days
        if days_until_effective < 0:
            effective_status = "in_effect"
        elif days_until_effective <= 30:
            effective_status = "effective_soon"
        else:
            effective_status = "scheduled"
    else:
        days_until_effective = None
        effective_status = "unknown"

    if cc_d is not None:
        days_until_comment_close: int | None = (cc_d - today).days
        if days_until_comment_close < 0:
            comment_status = "closed"
        elif days_until_comment_close <= 7:
            comment_status = "closing_soon"
        else:
            comment_status = "open"
    else:
        days_until_comment_close = None
        comment_status = "none"

    raw_type = clean_text(raw.get("type"))
    code = type_code_for(raw_type)
    if not code and raw_type:
        code = "OTHER"

    significant_raw = raw.get("significant")
    significant = significant_raw if isinstance(significant_raw, bool) else None

    president_obj = raw.get("president")
    president = clean_text(president_obj.get("name")) if isinstance(president_obj, dict) else ""
    eo = raw.get("executive_order_number")

    return {
        "document_number": docnum,
        "title": title,
        "type": raw_type,
        "type_code": code,
        "subtype": clean_text(raw.get("subtype")),
        "publication_date": publication_date,
        "effective_on": effective_on,
        "comments_close_on": comments_close_on,
        "abstract": clean_text(raw.get("abstract")),
        "action": clean_text(raw.get("action")),
        "dates_text": dates_text,
        "significant": significant,
        "agencies": agencies,
        "agency_names": agency_names,
        "agency_slugs": agency_slugs,
        "docket_ids": docket_ids,
        "primary_docket": pick_primary_docket(docket_ids),
        "rin_ids": rin_ids,
        "cfr_references": cfr_references,
        "topics": topics,
        "president": president,
        "executive_order_number": clean_text(eo) if eo not in (None, "") else "",
        "is_correction": is_correction,
        "is_withdrawal": is_withdrawal,
        "is_partial_withdrawal": is_partial_withdrawal,
        "partial_withdrawal": partial_withdrawal,
        "effective_on_from_dates": effective_on_from_dates,
        "correction_of": correction_of,
        "delay_signal_terms": delay_signal_terms,
        "has_delay_signal": bool(delay_signal_terms),
        "days_until_effective": days_until_effective,
        "effective_status": effective_status,
        "days_until_comment_close": days_until_comment_close,
        "comment_status": comment_status,
        "citation": clean_text(raw.get("citation")),
        "html_url": clean_text(raw.get("html_url")),
        "pdf_url": clean_text(raw.get("pdf_url")),
        "raw_text_url": clean_text(raw.get("raw_text_url")),
        # filled in later
        "family_key": "",
        "family_basis": "",
        "family_document_count": 0,
        "change_types": [],
        "previous_document_number": "",
        "effective_date_change": None,
        "comment_deadline_change": None,
        "history": None,
        "compliance_urgency_score": 0,
        "urgency_band": "informational",
        "urgency": {},
        "action_required": {},
        "data_warnings": [],
    }


# --------------------------------------------------------------------------- #
# rulemaking families
# --------------------------------------------------------------------------- #
def is_recurring_temporary_action(doc: dict[str, Any]) -> bool:
    """Fisheries inseason actions (`Temporary rule; closure/reallocation/…`) are recurring, short-lived
    actions that share one docket with unrelated actions — they are kept as standalone families."""
    return (doc.get("action") or "").strip().lower().startswith("temporary rule")


def build_families(docs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group documents into rulemaking families and sort each family chronologically.

    Family key rules (in order):
      1. RIN (regulation identifier number) — the same RIN is the same rulemaking.
         Exception: when one RIN carries two or more *different* non-empty dockets inside
         the batch (umbrella RINs such as FAA Airworthiness Directives, which use RIN
         2120-AA64 for thousands of unrelated ADs), the family is split by docket.
      2. No RIN -> primary docket ID (normalized).
      3. Neither -> the document itself (singleton family).
    """
    families: dict[str, list[dict[str, Any]]] = {}
    rin_groups: dict[str, list[dict[str, Any]]] = {}

    for doc in docs:
        if doc["rin_ids"]:
            rin_groups.setdefault(doc["rin_ids"][0], []).append(doc)
            continue
        dk = normalize_docket_id(doc["primary_docket"]) if doc["primary_docket"] else ""
        if dk and not is_recurring_temporary_action(doc):
            key = f"docket:{dk}"
            doc["family_key"] = key
            doc["family_basis"] = "docket"
        else:
            key = f"doc:{doc['document_number']}"
            doc["family_key"] = key
            doc["family_basis"] = "document"
        families.setdefault(key, []).append(doc)

    for rin, group in rin_groups.items():
        distinct = {normalize_docket_id(d["primary_docket"]) for d in group if d["primary_docket"]}
        if len(distinct) <= 1:
            key = f"rin:{rin}"
            for d in group:
                d["family_key"] = key
                d["family_basis"] = "rin"
            families.setdefault(key, []).extend(group)
        else:
            for d in group:
                dk = normalize_docket_id(d["primary_docket"]) if d["primary_docket"] else ""
                if dk:
                    key = f"rin:{rin}|docket:{dk}"
                    d["family_basis"] = "rin+docket"
                else:
                    key = f"rin:{rin}|no-docket"
                    d["family_basis"] = "rin"
                d["family_key"] = key
                families.setdefault(key, []).append(d)

    for key in families:
        families[key].sort(key=lambda d: (d["publication_date"], d["document_number"]))
        for d in families[key]:
            d["family_document_count"] = len(families[key])
    return families


def is_delay_notice(signal_terms: list[str], title_action: str, comment_deadline_change: dict[str, Any] | None = None) -> bool:
    """Decide whether detected delay language is a delay/postponement notice.

    Strong terms (delay, postpone, stay, suspend, withdraw, rescind, vacatur, defer, toll) always count.
    Soft terms (extension, reopen) only count when the title/action speaks about a comment period,
    deadline, effective date or compliance date, and no comment-deadline change was already recorded —
    so "Extensions of Credit" is not a delay notice, and "Extension of Comment Period" is reported as
    ``comment_deadline_changed`` instead.
    """
    if not signal_terms:
        return False
    if any(t in STRONG_DELAY_TERMS for t in signal_terms):
        return True
    soft = [t for t in signal_terms if t in SOFT_DELAY_TERMS]
    if not soft:
        return False
    if comment_deadline_change is not None:
        return False
    return bool(_DELAY_CONTEXT_RE.search(title_action or ""))


def annotate_timeline(docs: list[dict[str, Any]], truncated_start: bool = False) -> list[dict[str, Any]]:
    """Annotate a chronologically sorted family timeline with change types and deltas."""
    prev_eff = ""
    prev_cc = ""
    prev_eff_doc = ""
    prev_cc_doc = ""
    prev_docnum = ""

    for doc in docs:
        docnum = doc["document_number"]
        eff = doc["effective_on"]
        cc = doc["comments_close_on"]
        types: list[str] = []

        if not prev_docnum:
            if not truncated_start:
                types.append("new")
        else:
            types.append("related_action")

        eff_change = None
        cc_change = None
        withdrawal = is_withdrawal_doc(doc)
        partial_withdrawal = bool(doc.get("is_partial_withdrawal")) or is_partial_withdrawal_doc(doc)

        if withdrawal:
            # A withdrawal notice means the rule will NOT take effect: no effective-date change.
            types.append("withdrawn")
        elif partial_withdrawal:
            # Only some amendatory instructions are withdrawn; the rest of the rule stands.
            types.append("partially_withdrawn")
        else:
            if eff and prev_docnum and changes_effective_date(doc):
                # A postponement notice recites the earlier effective date in its own `dates` text
                # ("... again delayed until December 24, 2026 ... is further delayed until June 21, 2027");
                # the earlier document's API effective_on is often still the original 2025 date.
                own_prev = parse_previous_delayed_until_date(doc.get("dates_text") or "")
                base_prev = own_prev or prev_eff
                if base_prev and base_prev != eff:
                    delta = diff_days(eff, base_prev)
                    eff_change = {
                        "previous": base_prev,
                        "current": eff,
                        "delta_days": delta,
                        "direction": "delayed" if delta > 0 else "accelerated",
                        "previous_document_number": prev_eff_doc or prev_docnum,
                    }
                    types.append("effective_date_changed")

            if cc and prev_cc and cc != prev_cc and changes_comment_deadline(doc):
                delta = diff_days(cc, prev_cc)
                cc_change = {
                    "previous": prev_cc,
                    "current": cc,
                    "delta_days": delta,
                    "direction": "extended" if delta > 0 else "shortened",
                    "previous_document_number": prev_cc_doc or prev_docnum,
                }
                types.append("comment_deadline_changed")

            if is_delay_notice(doc["delay_signal_terms"], doc["title"] + " " + doc["action"], cc_change):
                types.append("delay_notice")
        if doc["is_correction"]:
            types.append("correction")

        doc["change_types"] = types
        doc["effective_date_change"] = eff_change
        doc["comment_deadline_change"] = cc_change
        doc["previous_document_number"] = prev_docnum
        doc["data_warnings"] = _data_warnings(types, eff_change, doc)

        if withdrawal:
            # keep the last real effective/comment dates; the withdrawal date is not a new baseline
            prev_docnum = docnum
            continue
        # A correction's own effective_on is when the correction applies, not the rule's effective date:
        # do not let it become the baseline that later delay notices are compared against.
        if eff and not (doc["is_correction"] and not eff_change):
            prev_eff, prev_eff_doc = eff, docnum
        if cc and not (doc["is_correction"] and not cc_change):
            prev_cc, prev_cc_doc = cc, docnum
        prev_docnum = docnum

    return docs


def _data_warnings(change_types: list[str], eff_change: dict[str, Any] | None, doc: dict[str, Any] | None = None) -> list[str]:
    warnings: list[str] = []
    if "delay_notice" in change_types and eff_change and eff_change.get("direction") == "accelerated":
        warnings.append(
            "Delay language in the title/action, but the Federal Register API effective_on moved earlier — "
            "verify against dates_text (the API sometimes keeps a placeholder effective_on on postponement notices)."
        )
    if eff_change and abs(eff_change.get("delta_days") or 0) > 365:
        warnings.append(
            "Date delta is larger than one year — the family may span a re-proposal; check the previous and current text."
        )
    if doc is not None:
        if doc.get("effective_on_from_dates"):
            warnings.append(
                "effective_on was read from the `dates` text, not the Federal Register API effective_on field "
                "(postponement notices keep a placeholder effective_on) — verify against the linked document."
            )
        if "delay_notice" in change_types and not eff_change and doc.get("has_delay_signal"):
            warnings.append(
                "Delay/postponement language is present but no new effective date could be read from the `dates` text — "
                "no effective-date delta is reported; verify the new date manually."
            )
    return warnings


def apply_history(doc: dict[str, Any], hist: dict[str, Any]) -> None:
    """Merge a prior-history lookup into a single-document family record."""
    types = list(doc["change_types"])
    prev_num = hist.get("previous_document_number") or ""
    if prev_num and "new" in types:
        types.remove("new")
        types.insert(0, "related_action")

    eff = doc["effective_on"]
    cc = doc["comments_close_on"]
    pe = hist.get("previous_effective_on") or ""
    pc = hist.get("previous_comments_close_on") or ""
    withdrawal = is_withdrawal_doc(doc)
    partial_withdrawal = bool(doc.get("is_partial_withdrawal")) or is_partial_withdrawal_doc(doc)

    if withdrawal:
        if "withdrawn" not in types:
            types.append("withdrawn")
    elif partial_withdrawal:
        if "partially_withdrawn" not in types:
            types.append("partially_withdrawn")
    else:
        own_prev = parse_previous_delayed_until_date(doc.get("dates_text") or "")
        postponement = bool(doc.get("effective_on_from_dates")) or bool(own_prev)
        # For a postponement the previous effective date must come from a `dates` text, not from the
        # earlier document's placeholder effective_on (which can still be the original rule date).
        if own_prev:
            pe_basis = own_prev
        elif postponement and not hist.get("previous_effective_from_dates"):
            pe_basis = ""
        else:
            pe_basis = pe
        if eff and pe_basis and eff != pe_basis and "effective_date_changed" not in types and changes_effective_date(doc):
            delta = diff_days(eff, pe_basis)
            doc["effective_date_change"] = {
                "previous": pe_basis,
                "current": eff,
                "delta_days": delta,
                "direction": "delayed" if delta > 0 else "accelerated",
                "previous_document_number": hist.get("previous_effective_document_number") or prev_num,
            }
            types.append("effective_date_changed")

        if cc and pc and cc != pc and "comment_deadline_changed" not in types and changes_comment_deadline(doc):
            delta = diff_days(cc, pc)
            doc["comment_deadline_change"] = {
                "previous": pc,
                "current": cc,
                "delta_days": delta,
                "direction": "extended" if delta > 0 else "shortened",
                "previous_document_number": hist.get("previous_comments_close_document_number") or prev_num,
            }
            types.append("comment_deadline_changed")

    doc["change_types"] = types
    if prev_num:
        doc["previous_document_number"] = prev_num
    # a comment-period extension or a withdrawal resolved through history is not a delay notice
    if "delay_notice" in doc["change_types"] and (withdrawal or partial_withdrawal or not is_delay_notice(
        doc.get("delay_signal_terms") or [],
        doc.get("title", "") + " " + doc.get("action", ""),
        doc.get("comment_deadline_change"),
    )):
        doc["change_types"] = [t for t in doc["change_types"] if t != "delay_notice"]
    doc["data_warnings"] = _data_warnings(doc["change_types"], doc.get("effective_date_change"), doc)
    doc["history"] = {
        "resolved": True,
        "lookup": hist.get("lookup"),
        "lookup_value": hist.get("lookup_value"),
        "upstream_document_count": hist.get("upstream_count"),
        "truncated": hist.get("truncated", False),
    }


# --------------------------------------------------------------------------- #
# scoring
# --------------------------------------------------------------------------- #
def band_for(score: int) -> str:
    if score >= BAND_CRITICAL:
        return "critical"
    if score >= BAND_HIGH:
        return "high"
    if score >= BAND_MEDIUM:
        return "medium"
    if score >= BAND_LOW:
        return "low"
    return "informational"


def timing_effective(days: int | None) -> tuple[int, str]:
    if days is None:
        return 0, "no effective date on the document"
    if days < 0:
        return TIMING_EFFECTIVE_IN_EFFECT, f"effective date passed {-days} day(s) ago (in effect)"
    for lo, hi, pts in TIMING_EFFECTIVE:
        if lo <= days <= hi:
            return pts, f"effective date in {days} day(s)"
    return 0, f"effective date in {days} day(s) (over 90 days out)"


def timing_comment(days: int | None) -> tuple[int, str]:
    if days is None:
        return 0, "no comment deadline on the document"
    if days < 0:
        return 0, f"comment deadline closed {-days} day(s) ago"
    for lo, hi, pts in TIMING_COMMENT:
        if lo <= days <= hi:
            return pts, f"comment deadline in {days} day(s)"
    return 0, f"comment deadline in {days} day(s) (over 60 days out)"


def scope_boost(doc: dict[str, Any]) -> tuple[int, list[str]]:
    pts = 0
    reasons: list[str] = []
    if doc.get("significant") is True:
        pts += SIGNIFICANT_POINTS
        reasons.append("E.O. 12866 significant")
    if doc.get("type_code") == "RULE":
        pts += RULE_POINTS
        reasons.append("final rule (binding)")
    return min(pts, SCOPE_CAP), reasons


def _base_event(doc: dict[str, Any]) -> tuple[int, str, str]:
    """Pick the strongest change event of a document -> (points, event label, reason)."""
    events: list[tuple[int, str, str]] = []
    eff_change = doc.get("effective_date_change")
    cc_change = doc.get("comment_deadline_change")
    types = doc.get("change_types") or []

    if eff_change:
        if eff_change.get("direction") == "accelerated":
            events.append(
                (
                    EVENT_POINTS["effective_date_accelerated"],
                    "effective_date_accelerated",
                    f"effective date moved EARLIER {eff_change['previous']} -> {eff_change['current']} "
                    f"({eff_change['delta_days']} days)",
                )
            )
        else:
            events.append(
                (
                    EVENT_POINTS["effective_date_delayed"],
                    "effective_date_delayed",
                    f"effective date moved LATER {eff_change['previous']} -> {eff_change['current']} "
                    f"(+{eff_change['delta_days']} days)",
                )
            )
    if cc_change:
        if cc_change.get("direction") == "shortened":
            events.append(
                (
                    EVENT_POINTS["comment_deadline_shortened"],
                    "comment_deadline_shortened",
                    f"comment deadline moved EARLIER {cc_change['previous']} -> {cc_change['current']} "
                    f"({cc_change['delta_days']} days)",
                )
            )
        else:
            events.append(
                (
                    EVENT_POINTS["comment_deadline_extended"],
                    "comment_deadline_extended",
                    f"comment deadline EXTENDED {cc_change['previous']} -> {cc_change['current']} "
                    f"(+{cc_change['delta_days']} days)",
                )
            )
    if "withdrawn" in types:
        events.append(
            (
                EVENT_POINTS["withdrawn"],
                "withdrawn",
                f"withdrawal notice — the rule will not take effect ({doc.get('action') or 'withdrawn'})",
            )
        )
    if "partially_withdrawn" in types:
        pwd = doc.get("partial_withdrawal") or {}
        affected = pwd.get("affected_parts") or []
        scope = ", ".join(affected) if affected else "part of the rule"
        events.append(
            (
                EVENT_POINTS["partially_withdrawn"],
                "partially_withdrawn",
                f"partial withdrawal — only {scope} withdrawn; the rest of the rule is not withdrawn",
            )
        )
    if "delay_notice" in types:
        terms = ", ".join(doc.get("delay_signal_terms") or []) or "delay"
        events.append((EVENT_POINTS["delay_notice"], "delay_notice", f"delay/postponement signal: {terms}"))
    if "correction" in types:
        events.append(
            (
                EVENT_POINTS["correction"],
                "correction",
                f"correction document (corrects {doc.get('correction_of') or 'an earlier document'})",
            )
        )
    if "new" in types:
        events.append((EVENT_POINTS["new"], "new", "first document in the rulemaking family timeline"))
    if "related_action" in types:
        events.append((EVENT_POINTS["related_action"], "related_action", "follow-up action in the same rulemaking family"))

    if not events:
        return 0, "none", "no change event detected"

    # strongest event wins; on ties prefer the more specific (non new/related_action) event
    events.sort(key=lambda e: (e[0], e[1] not in ("new", "related_action")), reverse=True)
    return events[0]


def score_change(doc: dict[str, Any]) -> dict[str, Any]:
    """Compute compliance_urgency_score / band / components for a change record."""
    base_pts, base_event, base_reason = _base_event(doc)

    eff_pts, eff_basis = timing_effective(doc.get("days_until_effective"))
    cc_pts, cc_basis = timing_comment(doc.get("days_until_comment_close"))
    types_now = doc.get("change_types") or []
    correction_only = (
        doc.get("is_correction")
        and not doc.get("effective_date_change")
        and not doc.get("comment_deadline_change")
        and "delay_notice" not in types_now
        and "withdrawn" not in types_now
        and "partially_withdrawn" not in types_now
    )
    if correction_only:
        # A correction does not create a new compliance deadline: its own effective date is not timing pressure.
        eff_pts, cc_pts = 0, 0
        eff_basis = cc_basis = "correction document — no new compliance deadline"
    if eff_pts >= cc_pts:
        timing_pts, timing_basis, timing_field = eff_pts, eff_basis, "effective_on"
    else:
        timing_pts, timing_basis, timing_field = cc_pts, cc_basis, "comments_close_on"

    scope_pts, scope_reasons = scope_boost(doc)

    raw_total = base_pts + timing_pts + scope_pts
    score = min(100, raw_total)
    band = band_for(score)

    urgency = {
        "compliance_urgency_score": score,
        "urgency_band": band,
        "components": {
            "base_event": {"points": base_pts, "event": base_event, "reason": base_reason},
            "timing_pressure": {"points": timing_pts, "field": timing_field, "basis": timing_basis},
            "scope_boost": {"points": scope_pts, "reasons": scope_reasons},
            "raw_total": raw_total,
            "capped": raw_total > 100,
        },
        "reasons": [r for r in [base_reason, timing_basis, *scope_reasons] if r],
    }

    doc["compliance_urgency_score"] = score
    doc["urgency_band"] = band
    doc["urgency"] = urgency
    doc["action_required"] = build_action(doc, band, urgency)
    return urgency


def score_deadline(doc: dict[str, Any], kind: str) -> dict[str, Any]:
    """Compute compliance_urgency_score for a deadline-radar item.

    kind = "effective" (effective-date deadline) | "comment" (comment-period deadline)
    """
    if kind == "effective":
        base_pts = DEADLINE_BASE_EFFECTIVE
        timing_pts, timing_basis = timing_effective(doc.get("days_until_effective"))
        base_event, base_reason = "effective_deadline", f"effective date {doc.get('effective_on')} on the calendar"
        timing_field = "effective_on"
    else:
        base_pts = DEADLINE_BASE_COMMENT
        timing_pts, timing_basis = timing_comment(doc.get("days_until_comment_close"))
        base_event, base_reason = "comment_deadline", f"comment period closes {doc.get('comments_close_on')}"
        timing_field = "comments_close_on"

    scope_pts, scope_reasons = scope_boost(doc)
    raw_total = base_pts + timing_pts + scope_pts
    score = min(100, raw_total)
    band = band_for(score)

    urgency = {
        "compliance_urgency_score": score,
        "urgency_band": band,
        "components": {
            "base_event": {"points": base_pts, "event": base_event, "reason": base_reason},
            "timing_pressure": {"points": timing_pts, "field": timing_field, "basis": timing_basis},
            "scope_boost": {"points": scope_pts, "reasons": scope_reasons},
            "raw_total": raw_total,
            "capped": raw_total > 100,
        },
        "reasons": [r for r in [base_reason, timing_basis, *scope_reasons] if r],
    }

    doc["compliance_urgency_score"] = score
    doc["urgency_band"] = band
    doc["urgency"] = urgency
    doc["action_required"] = build_action(doc, band, urgency, deadline_kind=kind)
    return urgency


_BAND_SUMMARY = {
    "critical": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
    "high": "Review now: a date/deadline change or a significant rule needs an owner this week.",
    "medium": "Plan action: schedule a review of the changed date or deadline and update compliance tracking.",
    "low": "Monitor: note the document and re-check whether your obligations are affected.",
    "informational": "Informational only: no obligation change detected.",
}


def build_action(
    doc: dict[str, Any], band: str, urgency: dict[str, Any] | None = None, deadline_kind: str | None = None
) -> dict[str, Any]:
    code, priority = ACTION_BY_BAND[band]
    steps: list[str] = []
    types = doc.get("change_types") or []

    eff_change = doc.get("effective_date_change")
    cc_change = doc.get("comment_deadline_change")

    if eff_change:
        if eff_change["direction"] == "accelerated":
            steps.append(
                f"Effective date moved EARLIER from {eff_change['previous']} to {eff_change['current']} "
                f"({eff_change['delta_days']} days). Update compliance calendars, controls and owner sign-offs "
                f"before {eff_change['current']}."
            )
        else:
            steps.append(
                f"Effective date moved LATER from {eff_change['previous']} to {eff_change['current']} "
                f"(+{eff_change['delta_days']} days). Re-plan implementation milestones against the new date."
            )
    if cc_change:
        if cc_change["direction"] == "shortened":
            steps.append(
                f"Comment deadline moved EARLIER from {cc_change['previous']} to {cc_change['current']} "
                f"({cc_change['delta_days']} days). Submit or update your comment before {cc_change['current']}."
            )
        else:
            steps.append(
                f"Comment deadline EXTENDED from {cc_change['previous']} to {cc_change['current']} "
                f"(+{cc_change['delta_days']} days). Update your comment plan; new deadline {cc_change['current']}."
            )
    if "withdrawn" in types:
        steps.append(
            "This rule was withdrawn and will not take effect. Stop or pause implementation work planned against it "
            "and confirm the withdrawal notice before closing compliance records."
        )
    if "partially_withdrawn" in types:
        pwd = doc.get("partial_withdrawal") or {}
        nums = pwd.get("affected_instructions") or []
        scope = (
            f"amendatory instructions {nums[0]}" if len(nums) == 1
            else f"amendatory instructions {', '.join(nums[:-1])} and {nums[-1]}" if nums
            else "some provisions of the rule"
        )
        steps.append(
            f"PARTIAL withdrawal: only {scope} are withdrawn; the rest of the rule is not withdrawn and the "
            "agency confirms the effective date for the remaining provisions. Do not stop work on the whole "
            "rule; check whether your obligations rely on the withdrawn parts and update only those."
        )
    if "delay_notice" in types and not (eff_change or cc_change):
        steps.append(
            "Read the delay/postponement notice and pause or reschedule the affected implementation tasks."
        )
    if "correction" in types:
        steps.append(
            "Check the correction text against the original document and update any internal summary or policy that "
            "relied on it."
        )
    if "new" in types and not (
        eff_change or cc_change or "withdrawn" in types or "partially_withdrawn" in types
    ):
        steps.append("Review the document summary and confirm whether it applies to your organization.")
    if "related_action" in types and not (
        eff_change
        or cc_change
        or "delay_notice" in types
        or "withdrawn" in types
        or "partially_withdrawn" in types
        or "correction" in types
    ):
        steps.append("Read this follow-up document alongside the earlier document in the same rulemaking family.")

    if deadline_kind == "effective" and doc.get("effective_on"):
        steps.insert(
            0,
            f"Effective date {doc['effective_on']} ({doc.get('days_until_effective')} day(s) away). "
            "Confirm implementation readiness and ownership now.",
        )
    elif deadline_kind == "comment" and doc.get("comments_close_on"):
        steps.insert(
            0,
            f"Comment period closes {doc['comments_close_on']} ({doc.get('days_until_comment_close')} day(s) away). "
            "Submit or update your comment.",
        )

    if band == "critical":
        steps.append("Escalate to the legal/compliance owner today and record the decision.")
    elif band == "high":
        steps.append("Assign an owner and confirm the impact within this week.")

    if not steps:
        steps.append("No action needed beyond noting the document.")

    return {
        "code": code,
        "priority": priority,
        "urgency_band": band,
        "summary": _BAND_SUMMARY[band],
        "steps": steps[:4],
    }


# --------------------------------------------------------------------------- #
# public record shaping
# --------------------------------------------------------------------------- #
def public_record(doc: dict[str, Any]) -> dict[str, Any]:
    """Change record returned in /v1/changes and /v1/rin-timeline `changes[]`."""
    return {
        "document_number": doc["document_number"],
        "title": doc["title"],
        "type": doc["type"],
        "type_code": doc["type_code"],
        "publication_date": doc["publication_date"],
        "citation": doc["citation"],
        "effective_on": doc["effective_on"],
        "days_until_effective": doc["days_until_effective"],
        "effective_status": doc["effective_status"],
        "comments_close_on": doc["comments_close_on"],
        "days_until_comment_close": doc["days_until_comment_close"],
        "comment_status": doc["comment_status"],
        "significant": doc["significant"],
        "agencies": doc["agency_names"],
        "agency_slugs": doc["agency_slugs"],
        "docket_ids": doc["docket_ids"],
        "primary_docket": doc["primary_docket"],
        "rin_ids": doc["rin_ids"],
        "cfr_references": doc["cfr_references"],
        "topics": doc["topics"],
        "family_key": doc["family_key"],
        "family_basis": doc["family_basis"],
        "family_document_count": doc["family_document_count"],
        "change_types": doc["change_types"],
        "previous_document_number": doc["previous_document_number"],
        "effective_date_change": doc["effective_date_change"],
        "comment_deadline_change": doc["comment_deadline_change"],
        "delay_signal_terms": doc["delay_signal_terms"],
        "is_correction": doc["is_correction"],
        "correction_of": doc["correction_of"],
        "is_partial_withdrawal": bool(doc.get("is_partial_withdrawal")),
        "partial_withdrawal": doc.get("partial_withdrawal"),
        "history": doc["history"],
        "data_warnings": doc["data_warnings"],
        "compliance_urgency_score": doc["compliance_urgency_score"],
        "urgency_band": doc["urgency_band"],
        "urgency": doc["urgency"],
        "action_required": doc["action_required"],
        "abstract": doc["abstract"],
        "action": doc["action"],
        "dates_text": doc["dates_text"],
        "html_url": doc["html_url"],
        "pdf_url": doc["pdf_url"],
        "raw_text_url": doc["raw_text_url"],
    }


def timeline_entry(doc: dict[str, Any]) -> dict[str, Any]:
    """Compact timeline row for /v1/rin-timeline `timeline[]`."""
    return {
        "publication_date": doc["publication_date"],
        "document_number": doc["document_number"],
        "type": doc["type"],
        "type_code": doc["type_code"],
        "title": doc["title"],
        "effective_on": doc["effective_on"],
        "comments_close_on": doc["comments_close_on"],
        "change_types": doc["change_types"],
        "effective_date_change": doc["effective_date_change"],
        "comment_deadline_change": doc["comment_deadline_change"],
        "previous_document_number": doc["previous_document_number"],
        "compliance_urgency_score": doc["compliance_urgency_score"],
        "urgency_band": doc["urgency_band"],
        "html_url": doc["html_url"],
    }


def deadline_record(doc: dict[str, Any], kind: str) -> dict[str, Any]:
    """Deadline-radar item for /v1/deadlines."""
    if kind == "effective":
        deadline_type = "effective_date"
        deadline_date = doc["effective_on"]
        days_remaining = doc["days_until_effective"]
    else:
        deadline_type = "comment_close"
        deadline_date = doc["comments_close_on"]
        days_remaining = doc["days_until_comment_close"]
    return {
        "deadline_type": deadline_type,
        "deadline_date": deadline_date,
        "days_remaining": days_remaining,
        "document_number": doc["document_number"],
        "title": doc["title"],
        "type": doc["type"],
        "type_code": doc["type_code"],
        "publication_date": doc["publication_date"],
        "citation": doc["citation"],
        "effective_on": doc["effective_on"],
        "comments_close_on": doc["comments_close_on"],
        "significant": doc["significant"],
        "agencies": doc["agency_names"],
        "agency_slugs": doc["agency_slugs"],
        "docket_ids": doc["docket_ids"],
        "rin_ids": doc["rin_ids"],
        "cfr_references": doc["cfr_references"],
        "family_key": doc["family_key"],
        "compliance_urgency_score": doc["compliance_urgency_score"],
        "urgency_band": doc["urgency_band"],
        "urgency": doc["urgency"],
        "action_required": doc["action_required"],
        "abstract": doc["abstract"],
        "html_url": doc["html_url"],
    }


# --------------------------------------------------------------------------- #
# upstream fetch helpers
# --------------------------------------------------------------------------- #
def _base_fields() -> list[tuple[str, str]]:
    return [("fields[]", f) for f in FR_FIELDS]


def _history_fields() -> list[tuple[str, str]]:
    return [("fields[]", f) for f in HISTORY_FIELDS]


def _common_filters(
    agencies: list[str] | None,
    cfr_title: int | None,
    cfr_part: str | None,
    keyword: str | None,
    rin: str | None,
    significant_only: bool,
) -> list[tuple[str, str]]:
    params: list[tuple[str, str]] = []
    for a in agencies or []:
        slug = clean_text(a).lower()
        if slug:
            params.append(("conditions[agencies][]", slug))
    if cfr_title is not None:
        params.append(("conditions[cfr][title]", str(cfr_title)))
    if cfr_part:
        part = clean_text(cfr_part)
        if part:
            params.append(("conditions[cfr][part]", part))
    if keyword:
        term = clean_text(keyword).replace('"', " ")
        if term:
            params.append(("conditions[term]", f'"{term}"'))
    if rin:
        params.append(("conditions[regulation_id_number]", clean_text(rin).upper()))
    if significant_only:
        params.append(("conditions[significant]", "1"))
    return params


def _fetch_pages(
    sc: SourceClient,
    base_params: list[tuple[str, str]],
    max_documents: int,
    max_pages: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Walk documents.json pages until max_documents / last page."""
    raw_docs: list[dict[str, Any]] = []
    meta: dict[str, Any] = {"pages_fetched": 0, "upstream_count": 0, "total_pages": 0, "truncated": False}
    page = 1
    while True:
        if max_pages is not None and page > max_pages:
            break
        resp = sc.documents(base_params + [("page", str(page))])
        meta["pages_fetched"] += 1
        results = resp.get("results") or []
        meta["upstream_count"] = int(resp.get("count") or meta["upstream_count"] or 0)
        meta["total_pages"] = int(resp.get("total_pages") or meta["total_pages"] or 0)
        if not results:
            break
        for raw in results:
            if len(raw_docs) >= max_documents:
                break
            if isinstance(raw, dict):
                raw_docs.append(raw)
        if len(raw_docs) >= max_documents:
            break
        if page >= meta["total_pages"] or len(results) < PAGE_SIZE:
            break
        page += 1
    meta["truncated"] = meta["upstream_count"] > len(raw_docs)
    return raw_docs, meta


def _history_effective_date(raw: dict[str, Any]) -> tuple[str, bool]:
    """Effective date of a prior document -> (date, read_from_dates_text).

    Postponement notices keep the original rule's effective date in the API `effective_on` field, so
    for a prior delay notice the real effective date is read from its `dates` text ("further delayed
    until December 24, 2026").
    """
    raw_eff = clean_text(raw.get("effective_on"))
    dates_text = clean_text(raw.get("dates"))
    if dates_text:
        title_action = " ".join([clean_text(raw.get("title")), clean_text(raw.get("action"))])
        signals = detect_delay_signals(title_action)
        if any(t in ("delay", "postpone", "stay", "suspend", "defer", "toll") for t in signals):
            delayed = parse_delayed_until_date(dates_text)
            if delayed:
                return delayed, True
    return (raw_eff if is_iso_date(raw_eff) else ""), False


def lookup_history(sc: SourceClient, kind: str, value: str, target: dict[str, Any]) -> dict[str, Any] | None:
    """Fetch earlier documents of a family (by RIN or docket) and find prior date values."""
    params: list[tuple[str, str]] = [
        ("order", "newest"),
        ("per_page", str(PAGE_SIZE)),
    ]
    params.extend(_history_fields())
    if kind == "rin":
        params.append(("conditions[regulation_id_number]", value))
    else:
        params.append(("conditions[docket_id]", value))

    resp = sc.documents(params)
    results = [r for r in (resp.get("results") or []) if isinstance(r, dict)]
    count = int(resp.get("count") or len(results))

    target_key = (target["publication_date"], target["document_number"])
    prior: list[tuple[tuple[str, str], dict[str, Any]]] = []
    for r in results:
        docnum = clean_text(r.get("document_number"))
        if not docnum or docnum == target["document_number"]:
            continue
        k = (clean_text(r.get("publication_date")), docnum)
        if k < target_key:
            prior.append((k, r))

    if not prior:
        return None

    prior.sort(key=lambda item: item[0], reverse=True)

    prev_eff = prev_eff_doc = prev_cc = prev_cc_doc = ""
    prev_eff_from_dates = False
    for _, r in prior:
        e, e_from_dates = _history_effective_date(r)
        c = clean_text(r.get("comments_close_on"))
        if not prev_eff and e:
            prev_eff, prev_eff_doc = e, clean_text(r.get("document_number"))
            prev_eff_from_dates = e_from_dates
        if not prev_cc and is_iso_date(c):
            prev_cc, prev_cc_doc = c, clean_text(r.get("document_number"))
        if prev_eff and prev_cc:
            break

    return {
        "lookup": kind,
        "lookup_value": value,
        "upstream_count": count,
        "truncated": count > len(results),
        "previous_document_number": prior[0][0][1],
        "previous_effective_on": prev_eff,
        "previous_effective_from_dates": prev_eff_from_dates,
        "previous_effective_document_number": prev_eff_doc,
        "previous_comments_close_on": prev_cc,
        "previous_comments_close_document_number": prev_cc_doc,
    }


def _count_bands(records: list[dict[str, Any]]) -> dict[str, int]:
    counts = {b: 0 for b in BANDS}
    for r in records:
        band = r.get("urgency_band")
        if band in counts:
            counts[band] += 1
    return counts


def _sorted_by_urgency(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # publication date desc first, then a stable sort by urgency score desc
    ordered = sorted(records, key=lambda r: (r.get("publication_date") or "", r.get("document_number") or ""), reverse=True)
    ordered.sort(key=lambda r: r.get("compliance_urgency_score") or 0, reverse=True)
    return ordered


def _as_of(today: date) -> str:
    return today.isoformat()


# --------------------------------------------------------------------------- #
# /v1/changes
# --------------------------------------------------------------------------- #
def changes_core(
    sc: SourceClient,
    today: date,
    *,
    rin: str | None = None,
    agencies: list[str] | None = None,
    cfr_title: int | None = None,
    cfr_part: str | None = None,
    keyword: str | None = None,
    document_types: list[str] | None = None,
    since: date | None = None,
    until: date | None = None,
    days: int = 30,
    significant_only: bool = False,
    change_type_filter: list[str] | None = None,
    min_urgency: int = 0,
    resolve_history: bool = True,
    max_history_lookups: int = 40,
    max_documents: int = 500,
    limit: int = 25,
) -> dict[str, Any]:
    type_codes = normalize_type_filters(document_types)
    type_filter = normalize_change_type_filters(change_type_filter)

    until_date = until or today
    since_date = since or (until_date - timedelta(days=days))
    if since_date > until_date:
        raise InputError("`since` must be on or before `until`.")
    if (until_date - since_date).days > 365:
        raise InputError("The requested window is longer than 365 days; narrow `days` or `since`.")

    params: list[tuple[str, str]] = [
        ("conditions[publication_date][gte]", since_date.isoformat()),
        ("conditions[publication_date][lte]", until_date.isoformat()),
        ("order", "newest"),
        ("per_page", str(PAGE_SIZE)),
    ]
    for code in type_codes:
        params.append(("conditions[type][]", code))
    params.extend(_common_filters(agencies, cfr_title, cfr_part, keyword, rin, significant_only))
    params.extend(_base_fields())

    raw_docs, fetch_meta = _fetch_pages(sc, params, max_documents)

    docs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in raw_docs:
        doc = normalize_document(raw, today)
        if doc is None or doc["document_number"] in seen:
            continue
        seen.add(doc["document_number"])
        docs.append(doc)

    families = build_families(docs)
    for fam_docs in families.values():
        annotate_timeline(fam_docs)

    # --- prior-history resolution for families with a single document in the window --- #
    lookups_used = 0
    history_resolved = 0
    single_docs: list[tuple[tuple[int, str, str], dict[str, Any], str, str]] = []
    for fam_docs in families.values():
        if len(fam_docs) != 1:
            continue
        doc = fam_docs[0]
        if doc["family_basis"] == "rin" and doc["rin_ids"]:
            kind, value = "rin", doc["rin_ids"][0]
        elif doc["primary_docket"]:
            kind, value = "docket", doc["primary_docket"]
        else:
            continue
        if not (doc["effective_on"] or doc["comments_close_on"] or doc["has_delay_signal"] or doc["is_correction"]):
            continue
        types_now = doc["change_types"]
        if "correction" in types_now:
            prio = 3
        elif "partially_withdrawn" in types_now:
            prio = 3
        elif "delay_notice" in types_now:
            prio = 3 if any(t in STRONG_DELAY_TERMS for t in doc["delay_signal_terms"]) else 2
        elif doc["type_code"] == "RULE" and doc["effective_on"]:
            prio = 1
        else:
            prio = 0
        single_docs.append(((prio, doc["publication_date"], doc["document_number"]), doc, kind, value))
    single_docs.sort(key=lambda item: item[0], reverse=True)

    if resolve_history and max_history_lookups > 0:
        selected = single_docs[:max_history_lookups]
        lookups_used = len(selected)
        if len(selected) > 1:
            # history lookups are independent GETs — run a small thread pool to keep latency low
            from concurrent.futures import ThreadPoolExecutor

            def _lookup(item):
                _, doc, kind, value = item
                try:
                    return item, lookup_history(sc, kind, value, doc)
                except Exception:  # a failed history lookup must not fail the whole response
                    return item, None

            with ThreadPoolExecutor(max_workers=5) as pool:
                results = list(pool.map(_lookup, selected))
        else:
            results = []
            for item in selected:
                try:
                    results.append((item, lookup_history(sc, item[2], item[3], item[1])))
                except Exception:
                    results.append((item, None))
        for item, hist in results:
            if hist:
                apply_history(item[1], hist)
                history_resolved += 1

    # --- scoring --- #
    for doc in docs:
        score_change(doc)

    # --- filters --- #
    filtered = docs
    if type_filter:
        filtered = [d for d in filtered if set(d["change_types"]) & set(type_filter)]
    if min_urgency > 0:
        filtered = [d for d in filtered if d["compliance_urgency_score"] >= min_urgency]
    filtered = _sorted_by_urgency(filtered)

    # --- summary over the filtered set --- #
    change_counts = {ct: 0 for ct in CHANGE_TYPES}
    for d in filtered:
        for ct in d["change_types"]:
            if ct in change_counts:
                change_counts[ct] += 1
    band_counts = _count_bands(filtered)
    highest = max((d["compliance_urgency_score"] for d in filtered), default=0)

    top_records = filtered[:limit]
    records = [public_record(d) for d in top_records]

    return {
        "query": {
            "rin": (rin or "").upper() or None,
            "agencies": agencies or [],
            "cfr_title": cfr_title,
            "cfr_part": cfr_part or None,
            "keyword": keyword or None,
            "document_types": type_codes or ["ALL"],
            "since": since_date.isoformat(),
            "until": until_date.isoformat(),
            "days": days,
            "significant_only": significant_only,
            "change_type": type_filter or None,
            "min_urgency": min_urgency,
            "resolve_history": resolve_history,
            "max_history_lookups": max_history_lookups,
            "max_documents": max_documents,
            "limit": limit,
        },
        "window": {"since": since_date.isoformat(), "until": until_date.isoformat()},
        "summary": {
            "documents_scanned": len(docs),
            "upstream_document_count": fetch_meta["upstream_count"],
            "families": len(families),
            "matched_documents": len(filtered),
            "documents_returned": len(records),
            "change_type_counts": change_counts,
            "urgency_band_counts": band_counts,
            "highest_urgency_score": highest,
            "critical_count": band_counts["critical"],
            "high_or_above_count": band_counts["critical"] + band_counts["high"],
            "history_resolved_documents": history_resolved,
        },
        "changes": records,
        "evidence": {
            "sources_checked": [FR_API],
            "as_of_date": _as_of(today),
            "api_requests": sc.requests,
            "cache_hits": sc.cache_hits,
            "pages_fetched": fetch_meta["pages_fetched"],
            "upstream_document_count": fetch_meta["upstream_count"],
            "upstream_total_pages": fetch_meta["total_pages"],
            "truncated": fetch_meta["truncated"],
            "history_lookups": lookups_used,
            "history_resolved_documents": history_resolved,
            "history_candidates": len(single_docs),
            "scoring_model": "v1.0",
        },
        "disclaimer": (
            "Informational regulatory-change data from the official Federal Register API (public domain). "
            "Not legal advice — verify against the linked document (html_url). Independent tool, not affiliated with "
            "the U.S. Office of the Federal Register or GPO."
        ),
    }


# --------------------------------------------------------------------------- #
# /v1/rin-timeline
# --------------------------------------------------------------------------- #
def rin_timeline_core(
    sc: SourceClient,
    today: date,
    *,
    rin: str,
    docket: str | None = None,
    limit: int = 100,
    min_urgency: int = 0,
) -> dict[str, Any]:
    rin_norm = clean_text(rin).upper()
    if not _RIN_RE.match(rin_norm):
        raise InputError(
            f"Invalid RIN `{rin}`. Expected the 8-character regulation identifier number like 3076-AA32 "
            "(4 digits, hyphen, 2 letters, 2 digits)."
        )
    docket_filter = clean_text(docket) or None

    params: list[tuple[str, str]] = [
        ("conditions[regulation_id_number]", rin_norm),
        ("order", "newest"),
        ("per_page", str(PAGE_SIZE)),
    ]
    if docket_filter:
        params.append(("conditions[docket_id]", docket_filter))
    params.extend(_base_fields())

    raw_docs, fetch_meta = _fetch_pages(sc, params, limit)

    docs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in raw_docs:
        doc = normalize_document(raw, today)
        if doc is None or doc["document_number"] in seen:
            continue
        seen.add(doc["document_number"])
        docs.append(doc)

    # timeline is presented oldest -> newest
    docs.sort(key=lambda d: (d["publication_date"], d["document_number"]))
    truncated_start = fetch_meta["truncated"] and len(docs) > 0
    families = build_families(docs)  # fills family_key/family_basis/family_document_count

    if len(families) > 1:
        # umbrella RIN (e.g. FAA Airworthiness Directives): diff only inside each docket family
        for fam_docs in families.values():
            annotate_timeline(fam_docs, truncated_start=False)
    else:
        annotate_timeline(docs, truncated_start=False)
        if truncated_start and docs:
            # The earliest returned document has older siblings upstream that were not fetched —
            # do not label it as a brand-new rulemaking.
            first = docs[0]
            if first["change_types"] and first["change_types"][0] == "new":
                first["change_types"] = [t for t in first["change_types"] if t != "new"]

    for doc in docs:
        score_change(doc)

    timeline = [timeline_entry(d) for d in docs]
    change_docs = [d for d in docs if set(d["change_types"]) & EVENT_CHANGE_TYPES]
    latest_change_doc = change_docs[-1] if change_docs else None
    if min_urgency > 0:
        change_docs = [d for d in change_docs if d["compliance_urgency_score"] >= min_urgency]
    change_docs = _sorted_by_urgency(change_docs)
    changes = [public_record(d) for d in change_docs]

    latest = docs[-1] if docs else None
    latest_change = public_record(latest_change_doc) if latest_change_doc else None

    warnings: list[str] = []
    if fetch_meta["upstream_count"] > 500:
        warnings.append(
            f"This RIN has {fetch_meta['upstream_count']} documents upstream — it looks like a shared umbrella RIN "
            "(e.g. FAA Airworthiness Directives use one RIN for thousands of unrelated rules). Pass `docket` to focus "
            "on one rulemaking, or use /v1/changes which splits umbrella RINs by docket."
        )
    if truncated_start:
        warnings.append(
            f"Only the newest {len(docs)} of {fetch_meta['upstream_count']} documents were fetched (limit={limit}); "
            "older timeline history was not evaluated."
        )

    summary = {
        "rin": rin_norm,
        "docket_filter": docket_filter,
        "document_count": len(docs),
        "upstream_document_count": fetch_meta["upstream_count"],
        "truncated": fetch_meta["truncated"],
        "first_publication_date": docs[0]["publication_date"] if docs else None,
        "last_publication_date": docs[-1]["publication_date"] if docs else None,
        "agencies": latest["agency_names"] if latest else [],
        "cfr_references": latest["cfr_references"] if latest else [],
        "docket_ids": latest["docket_ids"] if latest else [],
        "latest_title": latest["title"] if latest else None,
        "latest_document_number": latest["document_number"] if latest else None,
        "latest_effective_on": next((d["effective_on"] for d in reversed(docs) if d["effective_on"]), None),
        "latest_comments_close_on": next((d["comments_close_on"] for d in reversed(docs) if d["comments_close_on"]), None),
        "change_event_count": len(change_docs),
        "change_type_counts": {
            ct: sum(1 for d in docs if ct in d["change_types"])
            for ct in (
                "effective_date_changed",
                "comment_deadline_changed",
                "delay_notice",
                "withdrawn",
                "partially_withdrawn",
                "correction",
            )
        },
        "highest_urgency_score": max((d["compliance_urgency_score"] for d in docs), default=0),
    }
    # current status relative to today from the latest dated document
    eff_status_doc = next((d for d in reversed(docs) if d["effective_on"]), None)
    cc_status_doc = next((d for d in reversed(docs) if d["comments_close_on"]), None)
    summary["latest_effective_status"] = eff_status_doc["effective_status"] if eff_status_doc else "unknown"
    summary["latest_comment_status"] = cc_status_doc["comment_status"] if cc_status_doc else "none"
    summary["days_until_effective"] = eff_status_doc["days_until_effective"] if eff_status_doc else None
    summary["days_until_comment_close"] = cc_status_doc["days_until_comment_close"] if cc_status_doc else None

    return {
        "query": {"rin": rin_norm, "docket": docket_filter, "limit": limit, "min_urgency": min_urgency},
        "summary": summary,
        "latest_change": latest_change,
        "changes": changes,
        "timeline": timeline,
        "warnings": warnings,
        "evidence": {
            "sources_checked": [FR_API],
            "as_of_date": _as_of(today),
            "api_requests": sc.requests,
            "cache_hits": sc.cache_hits,
            "pages_fetched": fetch_meta["pages_fetched"],
            "upstream_document_count": fetch_meta["upstream_count"],
            "upstream_total_pages": fetch_meta["total_pages"],
            "truncated": fetch_meta["truncated"],
            "scoring_model": "v1.0",
        },
        "disclaimer": (
            "Informational regulatory-change data from the official Federal Register API (public domain). "
            "Not legal advice — verify against the linked documents (html_url). Independent tool, not affiliated with "
            "the U.S. Office of the Federal Register or GPO."
        ),
    }


# --------------------------------------------------------------------------- #
# /v1/deadlines
# --------------------------------------------------------------------------- #
def deadlines_core(
    sc: SourceClient,
    today: date,
    *,
    days_ahead: int = 30,
    lookback_days: int = 60,
    agencies: list[str] | None = None,
    cfr_title: int | None = None,
    cfr_part: str | None = None,
    keyword: str | None = None,
    rin: str | None = None,
    document_types: list[str] | None = None,
    significant_only: bool = False,
    include_effective: bool = True,
    include_comment: bool = True,
    min_urgency: int = 0,
    limit: int = 25,
    max_effective_pages: int = 3,
    max_comment_documents: int = 800,
) -> dict[str, Any]:
    if not include_effective and not include_comment:
        raise InputError("At least one of `include_effective` or `include_comment` must be true.")

    type_codes = normalize_type_filters(document_types)
    end_date = today + timedelta(days=days_ahead)
    common = _common_filters(agencies, cfr_title, cfr_part, keyword, rin, significant_only)
    type_params = [("conditions[type][]", code) for code in type_codes]

    effective_items: list[dict[str, Any]] = []
    comment_items: list[dict[str, Any]] = []
    eff_meta: dict[str, Any] = {"documents_scanned": 0, "pages_fetched": 0, "upstream_count": 0, "truncated": False}
    cc_meta: dict[str, Any] = {"documents_scanned": 0, "pages_fetched": 0, "upstream_count": 0, "truncated": False}

    if include_effective:
        params: list[tuple[str, str]] = [
            ("conditions[effective_date][gte]", today.isoformat()),
            ("conditions[effective_date][lte]", end_date.isoformat()),
            ("order", "oldest"),
            ("per_page", str(PAGE_SIZE)),
            *type_params,
            *common,
            *_base_fields(),
        ]
        raw_docs, meta = _fetch_pages(sc, params, PAGE_SIZE * max_effective_pages, max_pages=max_effective_pages)
        eff_meta = {
            "documents_scanned": len(raw_docs),
            "pages_fetched": meta["pages_fetched"],
            "upstream_count": meta["upstream_count"],
            "truncated": meta["truncated"],
        }
        seen: set[str] = set()
        for raw in raw_docs:
            doc = normalize_document(raw, today)
            if doc is None or doc["document_number"] in seen:
                continue
            seen.add(doc["document_number"])
            days = doc["days_until_effective"]
            if not doc["effective_on"] or days is None or days < 0 or days > days_ahead:
                continue
            score_deadline(doc, "effective")
            if doc["compliance_urgency_score"] < min_urgency:
                continue
            effective_items.append(doc)

    if include_comment:
        start_date = today - timedelta(days=lookback_days)
        params = [
            ("conditions[publication_date][gte]", start_date.isoformat()),
            ("conditions[publication_date][lte]", today.isoformat()),
            ("order", "newest"),
            ("per_page", str(PAGE_SIZE)),
            *type_params,
            *common,
            *_base_fields(),
        ]
        raw_docs, meta = _fetch_pages(sc, params, max_comment_documents)
        cc_meta = {
            "documents_scanned": len(raw_docs),
            "pages_fetched": meta["pages_fetched"],
            "upstream_count": meta["upstream_count"],
            "truncated": meta["truncated"],
        }
        seen = set()
        for raw in raw_docs:
            doc = normalize_document(raw, today)
            if doc is None or doc["document_number"] in seen:
                continue
            seen.add(doc["document_number"])
            days = doc["days_until_comment_close"]
            if not doc["comments_close_on"] or days is None or days < 0 or days > days_ahead:
                continue
            score_deadline(doc, "comment")
            if doc["compliance_urgency_score"] < min_urgency:
                continue
            comment_items.append(doc)

    eff_sorted = sorted(
        effective_items,
        key=lambda d: (-d["compliance_urgency_score"], d["days_until_effective"], d["document_number"]),
    )
    cc_sorted = sorted(
        comment_items,
        key=lambda d: (-d["compliance_urgency_score"], d["days_until_comment_close"], d["document_number"]),
    )

    eff_records = [deadline_record(d, "effective") for d in eff_sorted[:limit]]
    cc_records = [deadline_record(d, "comment") for d in cc_sorted[:limit]]

    all_scored = eff_sorted + cc_sorted
    band_counts = _count_bands([{"urgency_band": d["urgency_band"]} for d in all_scored])

    return {
        "query": {
            "days_ahead": days_ahead,
            "lookback_days": lookback_days,
            "agencies": agencies or [],
            "cfr_title": cfr_title,
            "cfr_part": cfr_part or None,
            "keyword": keyword or None,
            "rin": (rin or "").upper() or None,
            "document_types": type_codes or ["ALL"],
            "significant_only": significant_only,
            "include_effective": include_effective,
            "include_comment": include_comment,
            "min_urgency": min_urgency,
            "limit": limit,
        },
        "as_of": {
            "date": today.isoformat(),
            "window_end": end_date.isoformat(),
            "comment_scan_publication_from": (today - timedelta(days=lookback_days)).isoformat(),
            "comment_scan_publication_to": today.isoformat(),
        },
        "summary": {
            "effective_deadline_count": len(effective_items),
            "comment_deadline_count": len(comment_items),
            "effective_within_7_days": sum(1 for d in effective_items if d["days_until_effective"] <= 7),
            "comments_closing_within_7_days": sum(1 for d in comment_items if d["days_until_comment_close"] <= 7),
            "urgency_band_counts": band_counts,
            "critical_count": band_counts["critical"],
            "high_or_above_count": band_counts["critical"] + band_counts["high"],
        },
        "effective_deadlines": eff_records,
        "comment_deadlines": cc_records,
        "evidence": {
            "sources_checked": [FR_API],
            "as_of_date": _as_of(today),
            "api_requests": sc.requests,
            "cache_hits": sc.cache_hits,
            "effective_scan": eff_meta,
            "comment_scan": cc_meta,
            "scoring_model": "v1.0",
        },
        "disclaimer": (
            "Informational deadline radar from the official Federal Register API (public domain). "
            "Comment deadlines are scanned from documents published in the last `lookback_days` days (document types "
            "selected by `document_type`); effective dates come from the API's effective-date filter. Not legal advice — "
            "verify against the linked document (html_url). Independent tool, not affiliated with the U.S. Office of the "
            "Federal Register or GPO."
        ),
    }
