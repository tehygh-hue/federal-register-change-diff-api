# SAMPLE_OUTPUT — Federal Register Change-Diff Decision API

- Generated: 2026-12-25T14:17:36+00:00
- API version: **1.0.0** · service: `federal-register-change-diff`
- Reference date (`as_of`): **2026-12-23** (U.S. Eastern Time is the default; `as_of` overrides it)
- pytest result (mock + live): `142 passed in 10.61s`

All responses below were produced live: FastAPI `TestClient` → real federalregister.gov API v1 (captured 2026-12-23 UTC, no API keys). The Federal Register publishes new documents every business day, so counts, documents and scores will differ when you re-run; the scoring formula and response shape do not.

## 1. GET /health

```json
{
  "status": "ok",
  "service": "federal-register-change-diff",
  "version": "1.0.0",
  "sources": [
    "federalregister.gov/api/v1/documents.json"
  ]
}
```

## 2. GET /v1/changes?days=30&limit=5 — highest-urgency documents in the last 30 days

```bash
curl -s "$BASE_URL/v1/changes?days=30&limit=5"
```

Summary and evidence:

```json
{
  "summary": {
    "documents_scanned": 447,
    "upstream_document_count": 447,
    "families": 440,
    "matched_documents": 447,
    "documents_returned": 5,
    "change_type_counts": {
      "new": 404,
      "related_action": 43,
      "effective_date_changed": 6,
      "comment_deadline_changed": 13,
      "delay_notice": 14,
      "withdrawn": 5,
      "partially_withdrawn": 1,
      "correction": 21
    },
    "urgency_band_counts": {
      "critical": 2,
      "high": 77,
      "medium": 211,
      "low": 157,
      "informational": 0
    },
    "highest_urgency_score": 100,
    "critical_count": 2,
    "high_or_above_count": 79,
    "history_resolved_documents": 36
  },
  "window": {
    "since": "2026-11-23",
    "until": "2026-12-23"
  },
  "evidence": {
    "sources_checked": [
      "https://www.federalregister.gov/api/v1/documents.json"
    ],
    "as_of_date": "2026-12-23",
    "api_requests": 45,
    "cache_hits": 0,
    "pages_fetched": 5,
    "upstream_document_count": 447,
    "upstream_total_pages": 5,
    "truncated": false,
    "history_lookups": 40,
    "history_resolved_documents": 36,
    "history_candidates": 395,
    "scoring_model": "v1.0"
  }
}
```

Top 5 records (compact — decision fields only; the API returns the full record):

```json
[
  {
    "document_number": "2026-26112",
    "title": "Trichloroethylene (TCE); Regulation Under the Toxic Substances Control Act (TSCA); Compliance Date Extensions",
    "type": "Rule",
    "publication_date": "2026-12-23",
    "citation": "91 FR 85221",
    "effective_on": "2026-12-23",
    "days_until_effective": 0,
    "effective_status": "effective_soon",
    "comments_close_on": "",
    "days_until_comment_close": null,
    "comment_status": "none",
    "significant": null,
    "agencies": [
      "Environmental Protection Agency"
    ],
    "docket_ids": [
      "EPA-HQ-OPPT-2026-7327",
      "FRL-13574-02-OCSPP"
    ],
    "rin_ids": [
      "2070-AL45"
    ],
    "cfr_references": [
      "40 CFR 751"
    ],
    "family_key": "rin:2070-AL45",
    "family_basis": "rin",
    "change_types": [
      "related_action",
      "delay_notice"
    ],
    "previous_document_number": "2026-20964",
    "effective_date_change": null,
    "comment_deadline_change": null,
    "delay_signal_terms": [
      "extension"
    ],
    "is_correction": false,
    "correction_of": "",
    "history": {
      "resolved": true,
      "lookup": "rin",
      "lookup_value": "2070-AL45",
      "upstream_document_count": 2,
      "truncated": false
    },
    "data_warnings": [
      "Delay/postponement language is present but no new effective date could be read from the `dates` text — no effective-date delta is reported; verify the new date manually."
    ],
    "compliance_urgency_score": 100,
    "urgency_band": "critical",
    "urgency": {
      "compliance_urgency_score": 100,
      "urgency_band": "critical",
      "components": {
        "base_event": {
          "points": 45,
          "event": "delay_notice",
          "reason": "delay/postponement signal: extension"
        },
        "timing_pressure": {
          "points": 50,
          "field": "effective_on",
          "basis": "effective date in 0 day(s)"
        },
        "scope_boost": {
          "points": 5,
          "reasons": [
            "final rule (binding)"
          ]
        },
        "raw_total": 100,
        "capped": false
      },
      "reasons": [
        "delay/postponement signal: extension",
        "effective date in 0 day(s)",
        "final rule (binding)"
      ]
    },
    "action_required": {
      "code": "ACT_NOW",
      "priority": "P0",
      "urgency_band": "critical",
      "summary": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
      "steps": [
        "Read the delay/postponement notice and pause or reschedule the affected implementation tasks.",
        "Escalate to the legal/compliance owner today and record the decision."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/12/23/2026-26112/trichloroethylene-tce-regulation-under-the-toxic-substances-control-act-tsca-compliance-date"
  },
  {
    "document_number": "2026-26197",
    "title": "Procedures for Chemical Risk Evaluation Under the Toxic Substances Control Act (TSCA)",
    "type": "Rule",
    "publication_date": "2026-12-23",
    "citation": "91 FR 85962",
    "effective_on": "2026-12-23",
    "days_until_effective": 0,
    "effective_status": "effective_soon",
    "comments_close_on": "",
    "days_until_comment_close": null,
    "comment_status": "none",
    "significant": true,
    "agencies": [
      "Environmental Protection Agency"
    ],
    "docket_ids": [
      "EPA-HQ-OPPT-2025-0260",
      "FRL-8529.1-02-OCSPP"
    ],
    "rin_ids": [
      "2070-AL27"
    ],
    "cfr_references": [
      "40 CFR 702"
    ],
    "family_key": "rin:2070-AL27",
    "family_basis": "rin",
    "change_types": [
      "new"
    ],
    "previous_document_number": "",
    "effective_date_change": null,
    "comment_deadline_change": null,
    "delay_signal_terms": [],
    "is_correction": false,
    "correction_of": "",
    "history": null,
    "data_warnings": [],
    "compliance_urgency_score": 90,
    "urgency_band": "critical",
    "urgency": {
      "compliance_urgency_score": 90,
      "urgency_band": "critical",
      "components": {
        "base_event": {
          "points": 20,
          "event": "new",
          "reason": "first document in the rulemaking family timeline"
        },
        "timing_pressure": {
          "points": 50,
          "field": "effective_on",
          "basis": "effective date in 0 day(s)"
        },
        "scope_boost": {
          "points": 20,
          "reasons": [
            "E.O. 12866 significant",
            "final rule (binding)"
          ]
        },
        "raw_total": 90,
        "capped": false
      },
      "reasons": [
        "first document in the rulemaking family timeline",
        "effective date in 0 day(s)",
        "E.O. 12866 significant",
        "final rule (binding)"
      ]
    },
    "action_required": {
      "code": "ACT_NOW",
      "priority": "P0",
      "urgency_band": "critical",
      "summary": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
      "steps": [
        "Review the document summary and confirm whether it applies to your organization.",
        "Escalate to the legal/compliance owner today and record the decision."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/12/23/2026-26197/procedures-for-chemical-risk-evaluation-under-the-toxic-substances-control-act-tsca"
  },
  {
    "document_number": "2026-24609",
    "title": "Water Quality Standards To Protect Human Health in Florida",
    "type": "Rule",
    "publication_date": "2026-12-04",
    "citation": "91 FR 79499",
    "effective_on": "2027-01-04",
    "days_until_effective": 12,
    "effective_status": "effective_soon",
    "comments_close_on": "",
    "days_until_comment_close": null,
    "comment_status": "none",
    "significant": true,
    "agencies": [
      "Environmental Protection Agency"
    ],
    "docket_ids": [
      "EPA-HQ-OW-2023-0378",
      "FRL-10761-02-OW"
    ],
    "rin_ids": [
      "2040-AG31"
    ],
    "cfr_references": [
      "40 CFR 131"
    ],
    "family_key": "rin:2040-AG31",
    "family_basis": "rin",
    "change_types": [
      "new"
    ],
    "previous_document_number": "",
    "effective_date_change": null,
    "comment_deadline_change": null,
    "delay_signal_terms": [],
    "is_correction": false,
    "correction_of": "",
    "history": null,
    "data_warnings": [],
    "compliance_urgency_score": 80,
    "urgency_band": "high",
    "urgency": {
      "compliance_urgency_score": 80,
      "urgency_band": "high",
      "components": {
        "base_event": {
          "points": 20,
          "event": "new",
          "reason": "first document in the rulemaking family timeline"
        },
        "timing_pressure": {
          "points": 40,
          "field": "effective_on",
          "basis": "effective date in 12 day(s)"
        },
        "scope_boost": {
          "points": 20,
          "reasons": [
            "E.O. 12866 significant",
            "final rule (binding)"
          ]
        },
        "raw_total": 80,
        "capped": false
      },
      "reasons": [
        "first document in the rulemaking family timeline",
        "effective date in 12 day(s)",
        "E.O. 12866 significant",
        "final rule (binding)"
      ]
    },
    "action_required": {
      "code": "REVIEW_NOW",
      "priority": "P1",
      "urgency_band": "high",
      "summary": "Review now: a date/deadline change or a significant rule needs an owner this week.",
      "steps": [
        "Review the document summary and confirm whether it applies to your organization.",
        "Assign an owner and confirm the impact within this week."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/12/04/2026-24609/water-quality-standards-to-protect-human-health-in-florida"
  },
  {
    "document_number": "2026-24421",
    "title": "Special Registrations for Telemedicine and Limited State Telemedicine Registrations",
    "type": "Rule",
    "publication_date": "2026-12-02",
    "citation": "91 FR 77660",
    "effective_on": "2027-01-01",
    "days_until_effective": 9,
    "effective_status": "effective_soon",
    "comments_close_on": "",
    "days_until_comment_close": null,
    "comment_status": "none",
    "significant": true,
    "agencies": [
      "Justice Department",
      "Drug Enforcement Administration"
    ],
    "docket_ids": [
      "Docket No. DEA-407"
    ],
    "rin_ids": [
      "1117-AB40"
    ],
    "cfr_references": [
      "21 CFR 1300",
      "21 CFR 1301",
      "21 CFR 1304",
      "21 CFR 1306"
    ],
    "family_key": "rin:1117-AB40",
    "family_basis": "rin",
    "change_types": [
      "new"
    ],
    "previous_document_number": "",
    "effective_date_change": null,
    "comment_deadline_change": null,
    "delay_signal_terms": [],
    "is_correction": false,
    "correction_of": "",
    "history": null,
    "data_warnings": [],
    "compliance_urgency_score": 80,
    "urgency_band": "high",
    "urgency": {
      "compliance_urgency_score": 80,
      "urgency_band": "high",
      "components": {
        "base_event": {
          "points": 20,
          "event": "new",
          "reason": "first document in the rulemaking family timeline"
        },
        "timing_pressure": {
          "points": 40,
          "field": "effective_on",
          "basis": "effective date in 9 day(s)"
        },
        "scope_boost": {
          "points": 20,
          "reasons": [
            "E.O. 12866 significant",
            "final rule (binding)"
          ]
        },
        "raw_total": 80,
        "capped": false
      },
      "reasons": [
        "first document in the rulemaking family timeline",
        "effective date in 9 day(s)",
        "E.O. 12866 significant",
        "final rule (binding)"
      ]
    },
    "action_required": {
      "code": "REVIEW_NOW",
      "priority": "P1",
      "urgency_band": "high",
      "summary": "Review now: a date/deadline change or a significant rule needs an owner this week.",
      "steps": [
        "Review the document summary and confirm whether it applies to your organization.",
        "Assign an owner and confirm the impact within this week."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/12/02/2026-24421/special-registrations-for-telemedicine-and-limited-state-telemedicine-registrations"
  },
  {
    "document_number": "2026-23859",
    "title": "Oil and Gas and Sulfur Operations in the Outer Continental Shelf-Documents Incorporated by Reference",
    "type": "Proposed Rule",
    "publication_date": "2026-11-24",
    "citation": "91 FR 75789",
    "effective_on": "",
    "days_until_effective": null,
    "effective_status": "unknown",
    "comments_close_on": "2026-12-24",
    "days_until_comment_close": 1,
    "comment_status": "closing_soon",
    "significant": true,
    "agencies": [
      "Interior Department",
      "Safety and Environmental Enforcement Bureau"
    ],
    "docket_ids": [
      "Docket ID: MMA-2026-0166 EEAA021000 278E1700D2 ET1SF0000.EAQ000"
    ],
    "rin_ids": [
      "1014-AA56"
    ],
    "cfr_references": [
      "30 CFR 250"
    ],
    "family_key": "rin:1014-AA56",
    "family_basis": "rin",
    "change_types": [
      "new"
    ],
    "previous_document_number": "",
    "effective_date_change": null,
    "comment_deadline_change": null,
    "delay_signal_terms": [],
    "is_correction": false,
    "correction_of": "",
    "history": null,
    "data_warnings": [],
    "compliance_urgency_score": 80,
    "urgency_band": "high",
    "urgency": {
      "compliance_urgency_score": 80,
      "urgency_band": "high",
      "components": {
        "base_event": {
          "points": 20,
          "event": "new",
          "reason": "first document in the rulemaking family timeline"
        },
        "timing_pressure": {
          "points": 45,
          "field": "comments_close_on",
          "basis": "comment deadline in 1 day(s)"
        },
        "scope_boost": {
          "points": 15,
          "reasons": [
            "E.O. 12866 significant"
          ]
        },
        "raw_total": 80,
        "capped": false
      },
      "reasons": [
        "first document in the rulemaking family timeline",
        "comment deadline in 1 day(s)",
        "E.O. 12866 significant"
      ]
    },
    "action_required": {
      "code": "REVIEW_NOW",
      "priority": "P1",
      "urgency_band": "high",
      "summary": "Review now: a date/deadline change or a significant rule needs an owner this week.",
      "steps": [
        "Review the document summary and confirm whether it applies to your organization.",
        "Assign an owner and confirm the impact within this week."
      ]
    },
    "html_url": "https://www.federalregister.gov/documents/2026/11/24/2026-23859/oil-and-gas-and-sulfur-operations-in-the-outer-continental-shelf-documents-incorporated-by-reference"
  }
]
```

Urgency table for the same response:

| score | band | doc | type | change_types | effective_on | comments_close_on | title |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100 | critical | 2026-26112 | RULE | related_action, delay_notice | 2026-12-23 |  | Trichloroethylene (TCE); Regulation Under the Toxic Substances Control Act (TSCA); Compliance Date Extensions |
| 90 | critical | 2026-26197 | RULE | new | 2026-12-23 |  | Procedures for Chemical Risk Evaluation Under the Toxic Substances Control Act (TSCA) |
| 80 | high | 2026-24609 | RULE | new | 2027-01-04 |  | Water Quality Standards To Protect Human Health in Florida |
| 80 | high | 2026-24421 | RULE | new | 2027-01-01 |  | Special Registrations for Telemedicine and Limited State Telemedicine Registrations |
| 80 | high | 2026-23859 | PRORULE | new |  | 2026-12-24 | Oil and Gas and Sulfur Operations in the Outer Continental Shelf-Documents Incorporated by Reference |

## 3. GET /v1/changes with `change_type=effective_date_changed,comment_deadline_changed,delay_notice,correction`

Only documents that actually moved a date, or are delay/correction notices:

```bash
curl -s "$BASE_URL/v1/changes?days=30&limit=5&change_type=effective_date_changed,comment_deadline_changed,delay_notice,correction"
```

```json
{
  "summary": {
    "documents_scanned": 447,
    "upstream_document_count": 447,
    "families": 440,
    "matched_documents": 46,
    "documents_returned": 5,
    "change_type_counts": {
      "new": 7,
      "related_action": 39,
      "effective_date_changed": 6,
      "comment_deadline_changed": 13,
      "delay_notice": 14,
      "withdrawn": 0,
      "partially_withdrawn": 0,
      "correction": 21
    },
    "urgency_band_counts": {
      "critical": 1,
      "high": 10,
      "medium": 30,
      "low": 5,
      "informational": 0
    },
    "highest_urgency_score": 100,
    "critical_count": 1,
    "high_or_above_count": 11,
    "history_resolved_documents": 36
  }
}
```

| score | band | doc | type | change_types | delta | title |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | critical | 2026-26112 | RULE | related_action, delay_notice | — | Trichloroethylene (TCE); Regulation Under the Toxic Substances Control Act (TSCA); Compliance Date Extensions |
| 78 | high | 2026-25449 | RULE | related_action, delay_notice, effective_date_changed | — | Safety Zone; Mississippi River, New Orleans, LA |
| 78 | high | 2026-24887 | RULE | new, delay_notice | — | Imposition of Special Measure Prohibiting Certain Transmittal of Funds Involving MEXC Global; Extension of Effective Dat |
| 70 | high | 2026-25913 | RULE | related_action, delay_notice | — | Organic Certification Cost Share Program (OCCSP); Extension of Application Deadline |
| 70 | high | 2026-25469 | RULE | related_action, delay_notice | — | Rescinding the Requirement for Electronic Logging Device Operator's Manual Located in Commercial Motor Vehicles; Technic |

Full record of the top change:

```json
{
  "document_number": "2026-26112",
  "title": "Trichloroethylene (TCE); Regulation Under the Toxic Substances Control Act (TSCA); Compliance Date Extensions",
  "type": "Rule",
  "publication_date": "2026-12-23",
  "citation": "91 FR 85221",
  "effective_on": "2026-12-23",
  "days_until_effective": 0,
  "effective_status": "effective_soon",
  "comments_close_on": "",
  "days_until_comment_close": null,
  "comment_status": "none",
  "significant": null,
  "agencies": [
    "Environmental Protection Agency"
  ],
  "docket_ids": [
    "EPA-HQ-OPPT-2026-7327",
    "FRL-13574-02-OCSPP"
  ],
  "rin_ids": [
    "2070-AL45"
  ],
  "cfr_references": [
    "40 CFR 751"
  ],
  "family_key": "rin:2070-AL45",
  "family_basis": "rin",
  "change_types": [
    "related_action",
    "delay_notice"
  ],
  "previous_document_number": "2026-20964",
  "effective_date_change": null,
  "comment_deadline_change": null,
  "delay_signal_terms": [
    "extension"
  ],
  "is_correction": false,
  "correction_of": "",
  "history": {
    "resolved": true,
    "lookup": "rin",
    "lookup_value": "2070-AL45",
    "upstream_document_count": 2,
    "truncated": false
  },
  "data_warnings": [
    "Delay/postponement language is present but no new effective date could be read from the `dates` text — no effective-date delta is reported; verify the new date manually."
  ],
  "compliance_urgency_score": 100,
  "urgency_band": "critical",
  "urgency": {
    "compliance_urgency_score": 100,
    "urgency_band": "critical",
    "components": {
      "base_event": {
        "points": 45,
        "event": "delay_notice",
        "reason": "delay/postponement signal: extension"
      },
      "timing_pressure": {
        "points": 50,
        "field": "effective_on",
        "basis": "effective date in 0 day(s)"
      },
      "scope_boost": {
        "points": 5,
        "reasons": [
          "final rule (binding)"
        ]
      },
      "raw_total": 100,
      "capped": false
    },
    "reasons": [
      "delay/postponement signal: extension",
      "effective date in 0 day(s)",
      "final rule (binding)"
    ]
  },
  "action_required": {
    "code": "ACT_NOW",
    "priority": "P0",
    "urgency_band": "critical",
    "summary": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
    "steps": [
      "Read the delay/postponement notice and pause or reschedule the affected implementation tasks.",
      "Escalate to the legal/compliance owner today and record the decision."
    ]
  },
  "html_url": "https://www.federalregister.gov/documents/2026/12/23/2026-26112/trichloroethylene-tce-regulation-under-the-toxic-substances-control-act-tsca-compliance-date"
}
```

## 4. GET /v1/rin-timeline?rin=3076-AA32 — comment period extended (+15 days)

```bash
curl -s "$BASE_URL/v1/rin-timeline?rin=3076-AA32"
```

Summary:

```json
{
  "rin": "3076-AA32",
  "docket_filter": null,
  "document_count": 2,
  "upstream_document_count": 2,
  "truncated": false,
  "first_publication_date": "2026-12-04",
  "last_publication_date": "2026-12-22",
  "agencies": [
    "Federal Mediation and Conciliation Service"
  ],
  "cfr_references": [
    "29 CFR 1404"
  ],
  "docket_ids": [],
  "latest_title": "Federal Sector Labor Arbitration; Correction and Extension of Comment Period",
  "latest_document_number": "2026-25981",
  "latest_effective_on": null,
  "latest_comments_close_on": "2027-01-19",
  "change_event_count": 1,
  "change_type_counts": {
    "effective_date_changed": 0,
    "comment_deadline_changed": 1,
    "delay_notice": 0,
    "withdrawn": 0,
    "partially_withdrawn": 0,
    "correction": 0
  },
  "highest_urgency_score": 42,
  "latest_effective_status": "unknown",
  "latest_comment_status": "open",
  "days_until_effective": null,
  "days_until_comment_close": 27
}
```

Timeline:

```json
[
  {
    "publication_date": "2026-12-04",
    "document_number": "2026-24660",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Federal Sector Labor Arbitration",
    "effective_on": "",
    "comments_close_on": "2027-01-04",
    "change_types": [
      "new"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "",
    "compliance_urgency_score": 42,
    "urgency_band": "medium",
    "html_url": "https://www.federalregister.gov/documents/2026/12/04/2026-24660/federal-sector-labor-arbitration"
  },
  {
    "publication_date": "2026-12-22",
    "document_number": "2026-25981",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Federal Sector Labor Arbitration; Correction and Extension of Comment Period",
    "effective_on": "",
    "comments_close_on": "2027-01-19",
    "change_types": [
      "related_action",
      "comment_deadline_changed"
    ],
    "effective_date_change": null,
    "comment_deadline_change": {
      "previous": "2027-01-04",
      "current": "2027-01-19",
      "delta_days": 15,
      "direction": "extended",
      "previous_document_number": "2026-24660"
    },
    "previous_document_number": "2026-24660",
    "compliance_urgency_score": 42,
    "urgency_band": "medium",
    "html_url": "https://www.federalregister.gov/documents/2026/12/22/2026-25981/federal-sector-labor-arbitration-correction-and-extension-of-comment-period"
  }
]
```

`latest_change` (full record):

```json
{
  "document_number": "2026-25981",
  "title": "Federal Sector Labor Arbitration; Correction and Extension of Comment Period",
  "type": "Proposed Rule",
  "publication_date": "2026-12-22",
  "citation": "91 FR 84556",
  "effective_on": "",
  "days_until_effective": null,
  "effective_status": "unknown",
  "comments_close_on": "2027-01-19",
  "days_until_comment_close": 27,
  "comment_status": "open",
  "significant": null,
  "agencies": [
    "Federal Mediation and Conciliation Service"
  ],
  "docket_ids": [],
  "rin_ids": [
    "3076-AA32"
  ],
  "cfr_references": [
    "29 CFR 1404"
  ],
  "family_key": "rin:3076-AA32",
  "family_basis": "rin",
  "change_types": [
    "related_action",
    "comment_deadline_changed"
  ],
  "previous_document_number": "2026-24660",
  "effective_date_change": null,
  "comment_deadline_change": {
    "previous": "2027-01-04",
    "current": "2027-01-19",
    "delta_days": 15,
    "direction": "extended",
    "previous_document_number": "2026-24660"
  },
  "delay_signal_terms": [
    "extension"
  ],
  "is_correction": false,
  "correction_of": "",
  "history": null,
  "data_warnings": [],
  "compliance_urgency_score": 42,
  "urgency_band": "medium",
  "urgency": {
    "compliance_urgency_score": 42,
    "urgency_band": "medium",
    "components": {
      "base_event": {
        "points": 30,
        "event": "comment_deadline_extended",
        "reason": "comment deadline EXTENDED 2027-01-04 -> 2027-01-19 (+15 days)"
      },
      "timing_pressure": {
        "points": 12,
        "field": "comments_close_on",
        "basis": "comment deadline in 27 day(s)"
      },
      "scope_boost": {
        "points": 0,
        "reasons": []
      },
      "raw_total": 42,
      "capped": false
    },
    "reasons": [
      "comment deadline EXTENDED 2027-01-04 -> 2027-01-19 (+15 days)",
      "comment deadline in 27 day(s)"
    ]
  },
  "action_required": {
    "code": "PLAN_ACTION",
    "priority": "P2",
    "urgency_band": "medium",
    "summary": "Plan action: schedule a review of the changed date or deadline and update compliance tracking.",
    "steps": [
      "Comment deadline EXTENDED from 2027-01-04 to 2027-01-19 (+15 days). Update your comment plan; new deadline 2027-01-19."
    ]
  },
  "html_url": "https://www.federalregister.gov/documents/2026/12/22/2026-25981/federal-sector-labor-arbitration-correction-and-extension-of-comment-period"
}
```

## 5. GET /v1/rin-timeline?rin=2137-AF45 — comment deadline moved 2027-01-04 → 2027-01-19

```bash
curl -s "$BASE_URL/v1/rin-timeline?rin=2137-AF45"
```

Summary:

```json
{
  "rin": "2137-AF45",
  "docket_filter": null,
  "document_count": 3,
  "upstream_document_count": 3,
  "truncated": false,
  "first_publication_date": "2025-05-05",
  "last_publication_date": "2026-12-14",
  "agencies": [
    "Transportation Department",
    "Pipeline and Hazardous Materials Safety Administration"
  ],
  "cfr_references": [
    "49 CFR 191",
    "49 CFR 193"
  ],
  "docket_ids": [
    "Docket No. PHMSA-2019-0091"
  ],
  "latest_title": "Pipeline Safety: Amendments to Liquefied Natural Gas Facilities; Extension of Comment Period",
  "latest_document_number": "2026-25324",
  "latest_effective_on": null,
  "latest_comments_close_on": "2027-01-19",
  "change_event_count": 1,
  "change_type_counts": {
    "effective_date_changed": 0,
    "comment_deadline_changed": 1,
    "delay_notice": 0,
    "withdrawn": 0,
    "partially_withdrawn": 0,
    "correction": 0
  },
  "highest_urgency_score": 57,
  "latest_effective_status": "unknown",
  "latest_comment_status": "open",
  "days_until_effective": null,
  "days_until_comment_close": 27
}
```

Timeline:

```json
[
  {
    "publication_date": "2025-05-05",
    "document_number": "2025-07606",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Pipeline Safety: Amendments to Liquefied Natural Gas Facilities",
    "effective_on": "",
    "comments_close_on": "2025-07-07",
    "change_types": [
      "new"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "",
    "compliance_urgency_score": 35,
    "urgency_band": "low",
    "html_url": "https://www.federalregister.gov/documents/2025/05/05/2025-07606/pipeline-safety-amendments-to-liquefied-natural-gas-facilities"
  },
  {
    "publication_date": "2026-11-03",
    "document_number": "2026-22396",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Pipeline Safety: Amendments to Liquefied Natural Gas Facilities",
    "effective_on": "",
    "comments_close_on": "2027-01-04",
    "change_types": [
      "related_action"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "2025-07606",
    "compliance_urgency_score": 52,
    "urgency_band": "medium",
    "html_url": "https://www.federalregister.gov/documents/2026/11/03/2026-22396/pipeline-safety-amendments-to-liquefied-natural-gas-facilities"
  },
  {
    "publication_date": "2026-12-14",
    "document_number": "2026-25324",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Pipeline Safety: Amendments to Liquefied Natural Gas Facilities; Extension of Comment Period",
    "effective_on": "",
    "comments_close_on": "2027-01-19",
    "change_types": [
      "related_action",
      "comment_deadline_changed"
    ],
    "effective_date_change": null,
    "comment_deadline_change": {
      "previous": "2027-01-04",
      "current": "2027-01-19",
      "delta_days": 15,
      "direction": "extended",
      "previous_document_number": "2026-22396"
    },
    "previous_document_number": "2026-22396",
    "compliance_urgency_score": 57,
    "urgency_band": "medium",
    "html_url": "https://www.federalregister.gov/documents/2026/12/14/2026-25324/pipeline-safety-amendments-to-liquefied-natural-gas-facilities-extension-of-comment-period"
  }
]
```

`latest_change` (full record):

```json
{
  "document_number": "2026-25324",
  "title": "Pipeline Safety: Amendments to Liquefied Natural Gas Facilities; Extension of Comment Period",
  "type": "Proposed Rule",
  "publication_date": "2026-12-14",
  "citation": "91 FR 82180",
  "effective_on": "",
  "days_until_effective": null,
  "effective_status": "unknown",
  "comments_close_on": "2027-01-19",
  "days_until_comment_close": 27,
  "comment_status": "open",
  "significant": true,
  "agencies": [
    "Transportation Department",
    "Pipeline and Hazardous Materials Safety Administration"
  ],
  "docket_ids": [
    "Docket No. PHMSA-2019-0091"
  ],
  "rin_ids": [
    "2137-AF45"
  ],
  "cfr_references": [
    "49 CFR 191",
    "49 CFR 193"
  ],
  "family_key": "rin:2137-AF45",
  "family_basis": "rin",
  "change_types": [
    "related_action",
    "comment_deadline_changed"
  ],
  "previous_document_number": "2026-22396",
  "effective_date_change": null,
  "comment_deadline_change": {
    "previous": "2027-01-04",
    "current": "2027-01-19",
    "delta_days": 15,
    "direction": "extended",
    "previous_document_number": "2026-22396"
  },
  "delay_signal_terms": [
    "extension"
  ],
  "is_correction": false,
  "correction_of": "",
  "history": null,
  "data_warnings": [],
  "compliance_urgency_score": 57,
  "urgency_band": "medium",
  "urgency": {
    "compliance_urgency_score": 57,
    "urgency_band": "medium",
    "components": {
      "base_event": {
        "points": 30,
        "event": "comment_deadline_extended",
        "reason": "comment deadline EXTENDED 2027-01-04 -> 2027-01-19 (+15 days)"
      },
      "timing_pressure": {
        "points": 12,
        "field": "comments_close_on",
        "basis": "comment deadline in 27 day(s)"
      },
      "scope_boost": {
        "points": 15,
        "reasons": [
          "E.O. 12866 significant"
        ]
      },
      "raw_total": 57,
      "capped": false
    },
    "reasons": [
      "comment deadline EXTENDED 2027-01-04 -> 2027-01-19 (+15 days)",
      "comment deadline in 27 day(s)",
      "E.O. 12866 significant"
    ]
  },
  "action_required": {
    "code": "PLAN_ACTION",
    "priority": "P2",
    "urgency_band": "medium",
    "summary": "Plan action: schedule a review of the changed date or deadline and update compliance tracking.",
    "steps": [
      "Comment deadline EXTENDED from 2027-01-04 to 2027-01-19 (+15 days). Update your comment plan; new deadline 2027-01-19."
    ]
  },
  "html_url": "https://www.federalregister.gov/documents/2026/12/14/2026-25324/pipeline-safety-amendments-to-liquefied-natural-gas-facilities-extension-of-comment-period"
}
```

## 6. GET /v1/rin-timeline?rin=3150-AL43 — effective date moved EARLIER (correction)

```bash
curl -s "$BASE_URL/v1/rin-timeline?rin=3150-AL43"
```

Summary:

```json
{
  "rin": "3150-AL43",
  "docket_filter": null,
  "document_count": 4,
  "upstream_document_count": 4,
  "truncated": false,
  "first_publication_date": "2026-11-17",
  "last_publication_date": "2026-12-15",
  "agencies": [
    "Nuclear Regulatory Commission"
  ],
  "cfr_references": [
    "10 CFR 1",
    "10 CFR 2",
    "10 CFR 50",
    "10 CFR 52",
    "10 CFR 53",
    "10 CFR 54"
  ],
  "docket_ids": [
    "NRC-2025-0974"
  ],
  "latest_title": "Advisory Committee on Reactor Safeguards; Correction",
  "latest_document_number": "2026-25489",
  "latest_effective_on": "2026-12-15",
  "latest_comments_close_on": "2026-12-17",
  "change_event_count": 2,
  "change_type_counts": {
    "effective_date_changed": 0,
    "comment_deadline_changed": 0,
    "delay_notice": 0,
    "withdrawn": 0,
    "partially_withdrawn": 0,
    "correction": 2
  },
  "highest_urgency_score": 40,
  "latest_effective_status": "in_effect",
  "latest_comment_status": "closed",
  "days_until_effective": -8,
  "days_until_comment_close": -6
}
```

Timeline:

```json
[
  {
    "publication_date": "2026-11-17",
    "document_number": "2026-23342",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Advisory Committee on Reactor Safeguards Functions",
    "effective_on": "",
    "comments_close_on": "2026-12-17",
    "change_types": [
      "new"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "",
    "compliance_urgency_score": 20,
    "urgency_band": "low",
    "html_url": "https://www.federalregister.gov/documents/2026/11/17/2026-23342/advisory-committee-on-reactor-safeguards-functions"
  },
  {
    "publication_date": "2026-11-17",
    "document_number": "2026-23343",
    "type": "Rule",
    "type_code": "RULE",
    "title": "Advisory Committee on Reactor Safeguards Functions",
    "effective_on": "2027-02-01",
    "comments_close_on": "2026-12-17",
    "change_types": [
      "related_action"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "2026-23342",
    "compliance_urgency_score": 35,
    "urgency_band": "low",
    "html_url": "https://www.federalregister.gov/documents/2026/11/17/2026-23343/advisory-committee-on-reactor-safeguards-functions"
  },
  {
    "publication_date": "2026-12-15",
    "document_number": "2026-25488",
    "type": "Rule",
    "type_code": "RULE",
    "title": "Advisory Committee on Reactor Safeguards; Correction",
    "effective_on": "2027-02-01",
    "comments_close_on": "",
    "change_types": [
      "related_action",
      "correction"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "2026-23343",
    "compliance_urgency_score": 40,
    "urgency_band": "medium",
    "html_url": "https://www.federalregister.gov/documents/2026/12/15/2026-25488/advisory-committee-on-reactor-safeguards-correction"
  },
  {
    "publication_date": "2026-12-15",
    "document_number": "2026-25489",
    "type": "Proposed Rule",
    "type_code": "PRORULE",
    "title": "Advisory Committee on Reactor Safeguards; Correction",
    "effective_on": "2026-12-15",
    "comments_close_on": "",
    "change_types": [
      "related_action",
      "correction"
    ],
    "effective_date_change": null,
    "comment_deadline_change": null,
    "previous_document_number": "2026-25488",
    "compliance_urgency_score": 35,
    "urgency_band": "low",
    "html_url": "https://www.federalregister.gov/documents/2026/12/15/2026-25489/advisory-committee-on-reactor-safeguards-correction"
  }
]
```

`latest_change` (full record):

```json
{
  "document_number": "2026-25489",
  "title": "Advisory Committee on Reactor Safeguards; Correction",
  "type": "Proposed Rule",
  "publication_date": "2026-12-15",
  "citation": "91 FR 82715",
  "effective_on": "2026-12-15",
  "days_until_effective": -8,
  "effective_status": "in_effect",
  "comments_close_on": "",
  "days_until_comment_close": null,
  "comment_status": "none",
  "significant": null,
  "agencies": [
    "Nuclear Regulatory Commission"
  ],
  "docket_ids": [
    "NRC-2025-0974"
  ],
  "rin_ids": [
    "3150-AL43"
  ],
  "cfr_references": [
    "10 CFR 1",
    "10 CFR 2",
    "10 CFR 50",
    "10 CFR 52",
    "10 CFR 53",
    "10 CFR 54"
  ],
  "family_key": "rin:3150-AL43",
  "family_basis": "rin",
  "change_types": [
    "related_action",
    "correction"
  ],
  "previous_document_number": "2026-25488",
  "effective_date_change": null,
  "comment_deadline_change": null,
  "delay_signal_terms": [],
  "is_correction": true,
  "correction_of": "",
  "history": null,
  "data_warnings": [],
  "compliance_urgency_score": 35,
  "urgency_band": "low",
  "urgency": {
    "compliance_urgency_score": 35,
    "urgency_band": "low",
    "components": {
      "base_event": {
        "points": 35,
        "event": "correction",
        "reason": "correction document (corrects an earlier document)"
      },
      "timing_pressure": {
        "points": 0,
        "field": "effective_on",
        "basis": "correction document — no new compliance deadline"
      },
      "scope_boost": {
        "points": 0,
        "reasons": []
      },
      "raw_total": 35,
      "capped": false
    },
    "reasons": [
      "correction document (corrects an earlier document)",
      "correction document — no new compliance deadline"
    ]
  },
  "action_required": {
    "code": "MONITOR",
    "priority": "P3",
    "urgency_band": "low",
    "summary": "Monitor: note the document and re-check whether your obligations are affected.",
    "steps": [
      "Check the correction text against the original document and update any internal summary or policy that relied on it."
    ]
  },
  "html_url": "https://www.federalregister.gov/documents/2026/12/15/2026-25489/advisory-committee-on-reactor-safeguards-correction"
}
```

## 7. GET /v1/deadlines?days_ahead=30&limit=5 — upcoming effective dates and comment deadlines

```bash
curl -s "$BASE_URL/v1/deadlines?days_ahead=30&limit=5"
```

```json
{
  "as_of": {
    "date": "2026-12-23",
    "window_end": "2027-01-22",
    "comment_scan_publication_from": "2026-10-24",
    "comment_scan_publication_to": "2026-12-23"
  },
  "summary": {
    "effective_deadline_count": 198,
    "comment_deadline_count": 162,
    "effective_within_7_days": 55,
    "comments_closing_within_7_days": 33,
    "urgency_band_counts": {
      "critical": 4,
      "high": 149,
      "medium": 120,
      "low": 87,
      "informational": 0
    },
    "critical_count": 4,
    "high_or_above_count": 153
  },
  "evidence": {
    "sources_checked": [
      "https://www.federalregister.gov/api/v1/documents.json"
    ],
    "as_of_date": "2026-12-23",
    "api_requests": 10,
    "cache_hits": 0,
    "effective_scan": {
      "documents_scanned": 198,
      "pages_fetched": 2,
      "upstream_count": 198,
      "truncated": false
    },
    "comment_scan": {
      "documents_scanned": 788,
      "pages_fetched": 8,
      "upstream_count": 788,
      "truncated": false
    },
    "scoring_model": "v1.0"
  }
}
```

Effective-date deadlines (top 5):

| score | band | doc | type | effective_on | days_left | sig | title |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 90 | critical | 2026-26197 | RULE | 2026-12-23 | 0 | True | Procedures for Chemical Risk Evaluation Under the Toxic Substances Control Act (TSCA) |
| 90 | critical | 2026-21943 | RULE | 2026-12-28 | 5 | True | Health Data, Technology, and Interoperability: ONC Deregulatory Actions To Unleash Prosperity |
| 90 | critical | 2026-25282 | RULE | 2026-12-28 | 5 | True | Health Data, Technology, and Interoperability: ONC Deregulatory Actions To Unleash Prosperity; Correction |
| 85 | critical | 2026-26178 | PRORULE | 2026-12-23 | 0 | True | Pipeline Safety: Repair Criteria for Hazardous Liquid and Gas Transmission Pipelines; Correction |
| 80 | high | 2026-01648 | RULE | 2026-12-31 | 8 | True | Horse Protection Amendments; Further Postponement of Regulations |

Comment-period deadlines (top 5):

| score | band | doc | type | comments_close_on | days_left | sig | title |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 80 | high | 2026-23859 | PRORULE | 2026-12-24 | 1 | True | Oil and Gas and Sulfur Operations in the Outer Continental Shelf-Documents Incorporated by Reference |
| 70 | high | 2026-23926 | RULE | 2026-12-24 | 1 | False | Airworthiness Directives; The Boeing Company Airplanes |
| 65 | high | 2026-23762 | PRORULE | 2026-12-23 | 0 | — | Regulations Implementing the Privacy Act |
| 65 | high | 2026-23830 | PRORULE | 2026-12-23 | 0 | — | Connect America Fund; A National Broadband Plan for Our Future High-Cost Universal Support, Reforming the High-Cost Prog |
| 65 | high | 2026-22833 | PRORULE | 2026-12-24 | 1 | — | Television Broadcasting Services Odessa, Texas |

Full record of the top effective-date deadline:

```json
{
  "deadline_type": "effective_date",
  "deadline_date": "2026-12-23",
  "days_remaining": 0,
  "document_number": "2026-26197",
  "title": "Procedures for Chemical Risk Evaluation Under the Toxic Substances Control Act (TSCA)",
  "type": "Rule",
  "type_code": "RULE",
  "publication_date": "2026-12-23",
  "citation": "91 FR 85962",
  "effective_on": "2026-12-23",
  "comments_close_on": "",
  "significant": true,
  "agencies": [
    "Environmental Protection Agency"
  ],
  "agency_slugs": [
    "environmental-protection-agency"
  ],
  "docket_ids": [
    "EPA-HQ-OPPT-2025-0260",
    "FRL-8529.1-02-OCSPP"
  ],
  "rin_ids": [
    "2070-AL27"
  ],
  "cfr_references": [
    "40 CFR 702"
  ],
  "family_key": "",
  "compliance_urgency_score": 90,
  "urgency_band": "critical",
  "urgency": {
    "compliance_urgency_score": 90,
    "urgency_band": "critical",
    "components": {
      "base_event": {
        "points": 20,
        "event": "effective_deadline",
        "reason": "effective date 2026-12-23 on the calendar"
      },
      "timing_pressure": {
        "points": 50,
        "field": "effective_on",
        "basis": "effective date in 0 day(s)"
      },
      "scope_boost": {
        "points": 20,
        "reasons": [
          "E.O. 12866 significant",
          "final rule (binding)"
        ]
      },
      "raw_total": 90,
      "capped": false
    },
    "reasons": [
      "effective date 2026-12-23 on the calendar",
      "effective date in 0 day(s)",
      "E.O. 12866 significant",
      "final rule (binding)"
    ]
  },
  "action_required": {
    "code": "ACT_NOW",
    "priority": "P0",
    "urgency_band": "critical",
    "summary": "Immediate action: a compliance date or deadline is in effect or lands within days, or a final rule was just changed.",
    "steps": [
      "Effective date 2026-12-23 (0 day(s) away). Confirm implementation readiness and ownership now.",
      "Escalate to the legal/compliance owner today and record the decision."
    ]
  },
  "abstract": "The U.S. Environmental Protection Agency (EPA) is finalizing amendments to the procedural framework rule for conducting risk evaluations under the Toxic Substances Control Act (TSCA). Specifically, EPA is amending rule provisions related to certain regulatory definitions, the scoping of risk evaluations, the scope of risk determinations, what EPA considers in conducting risk evaluations and making risk determinations, the process for revising risk evaluation documents, and the requirements for manufacturer-requested risk evaluations. These changes are intended to align the procedural framework rule with the best reading of the statute and to ensure that the procedural framework rule does not impede the timely completion of risk evaluations or impair the effective and efficient protection of health and the environment.",
  "html_url": "https://www.federalregister.gov/documents/2026/12/23/2026-26197/procedures-for-chemical-risk-evaluation-under-the-toxic-substances-control-act-tsca"
}
```

Full record of the top comment deadline:

```json
{
  "deadline_type": "comment_close",
  "deadline_date": "2026-12-24",
  "days_remaining": 1,
  "document_number": "2026-23859",
  "title": "Oil and Gas and Sulfur Operations in the Outer Continental Shelf-Documents Incorporated by Reference",
  "type": "Proposed Rule",
  "type_code": "PRORULE",
  "publication_date": "2026-11-24",
  "citation": "91 FR 75789",
  "effective_on": "",
  "comments_close_on": "2026-12-24",
  "significant": true,
  "agencies": [
    "Interior Department",
    "Safety and Environmental Enforcement Bureau"
  ],
  "agency_slugs": [
    "interior-department",
    "safety-and-environmental-enforcement-bureau"
  ],
  "docket_ids": [
    "Docket ID: MMA-2026-0166 EEAA021000 278E1700D2 ET1SF0000.EAQ000"
  ],
  "rin_ids": [
    "1014-AA56"
  ],
  "cfr_references": [
    "30 CFR 250"
  ],
  "family_key": "",
  "compliance_urgency_score": 80,
  "urgency_band": "high",
  "urgency": {
    "compliance_urgency_score": 80,
    "urgency_band": "high",
    "components": {
      "base_event": {
        "points": 20,
        "event": "comment_deadline",
        "reason": "comment period closes 2026-12-24"
      },
      "timing_pressure": {
        "points": 45,
        "field": "comments_close_on",
        "basis": "comment deadline in 1 day(s)"
      },
      "scope_boost": {
        "points": 15,
        "reasons": [
          "E.O. 12866 significant"
        ]
      },
      "raw_total": 80,
      "capped": false
    },
    "reasons": [
      "comment period closes 2026-12-24",
      "comment deadline in 1 day(s)",
      "E.O. 12866 significant"
    ]
  },
  "action_required": {
    "code": "REVIEW_NOW",
    "priority": "P1",
    "urgency_band": "high",
    "summary": "Review now: a date/deadline change or a significant rule needs an owner this week.",
    "steps": [
      "Comment period closes 2026-12-24 (1 day(s) away). Submit or update your comment.",
      "Assign an owner and confirm the impact within this week."
    ]
  },
  "abstract": "The Department of the Interior (DOI or Department), through Marine Minerals Administration (MMA), is incorporating by reference a collection of production measurement industry standards and safety industry standards into its regulations governing oil, gas, and sulfur operations on the Outer Continental Shelf (OCS). Incorporation of these documents by reference will provide industry with up-to-date, minimum requirements for measuring oil and gas production volumes and enhancing safety. Compliance with these standards will reduce uncertainty in the measurement of oil and gas production and update the minimum standards in the safety regulations.",
  "html_url": "https://www.federalregister.gov/documents/2026/11/24/2026-23859/oil-and-gas-and-sulfur-operations-in-the-outer-continental-shelf-documents-incorporated-by-reference"
}
```

## 8. Error responses

`GET /v1/rin-timeline?rin=3076-AA3` (malformed RIN) → HTTP 422:

```json
{
  "detail": "Invalid RIN `3076-AA3`. Expected the 8-character regulation identifier number like 3076-AA32 (4 digits, hyphen, 2 letters, 2 digits)."
}
```

`GET /v1/changes?document_type=COMMENT` (unknown type token) → HTTP 422:

```json
{
  "detail": "Unsupported document_type `COMMENT`. Use a comma-separated list of RULE, PRORULE, NOTICE, PRESDOC or ALL."
}
```

`GET /v1/changes?since=2026-12-20&until=2026-12-01` (since after until) → HTTP 422:

```json
{
  "detail": "`since` must be on or before `until`."
}
```

`GET /v1/deadlines?days_ahead=0` (out of range) → HTTP 422:

```json
{
  "detail": [
    {
      "type": "greater_than_equal",
      "loc": [
        "query",
        "days_ahead"
      ],
      "msg": "Input should be greater than or equal to 1",
      "input": "0",
      "ctx": {
        "ge": 1
      }
    }
  ]
}
```

Validation failures return HTTP **422** (`detail` string or Pydantic error list); when `RAPIDAPI_PROXY_SECRET` is configured, a missing/invalid `X-RapidAPI-Proxy-Secret` returns **401**; if the Federal Register API is unavailable (HTTP 5xx/429 after retries) the API returns **503**; a query condition the Federal Register API rejects (HTTP 400) is surfaced as **422**.

## 9. Reproduce

```bash
cd monetization_2500/rapidapi-04-federal-register-diff
python3 -m pytest -q                  # mocked + live tests
python3 -m pytest -q -m 'not live'    # mocked only (offline)
uvicorn app.main:app --reload --port 8000
curl -s http://127.0.0.1:8000/health
curl -s "http://127.0.0.1:8000/v1/changes?days=30&limit=5"
curl -s "http://127.0.0.1:8000/v1/rin-timeline?rin=3076-AA32"
curl -s "http://127.0.0.1:8000/v1/deadlines?days_ahead=30&limit=5"
python3 scripts/build_docs.py        # docs/openapi.json + docs/SAMPLE_OUTPUT.md 재생성
```
