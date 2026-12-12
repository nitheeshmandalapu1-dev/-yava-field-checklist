# `POST /score`: JSON contract (v1.2)

Status: **AGREED** with Nitheesh (v1.0). v1.1 adds `fixes` (request) and `fixes_applied` (response) for corrected mode. v1.2 adds `answers` (request, evidence format), `summary.control_score` and `evidence` (response). All additions are optional; existing requests work unchanged. Implemented in `app/score.py`, tested in `tests/test_score_api.py`.
Example request: `config/example_request_alpha.json`. Interactive docs: run the app and open `/docs`.

---

## Request

```json
{
  "checklist_version": "v1",
  "mode": "workbook",
  "facility": {
    "name": "Facility Alpha",
    "type": "Critical Infrastructure",
    "region": "Kenya",
    "asset_value_at_risk": 50000000,
    "daily_revenue_at_risk": 120000,
    "downtime_days": 5,
    "criticality_factor": 1.4,
    "historical_incident_factor": 1.0,
    "threat_environment_score": 65,
    "external_accessibility_score": 60,
    "connectivity_exposure_score": 70,
    "domain_weights": { "physical": 0.35, "cyber": 0.35, "operational": 0.30 }
  },
  "ratings": {
    "PHY-PER-01": 3,
    "PHY-PER-02": 3,
    "CYB-VUL-01": null,
    "...": "one entry per check id, 0 to 5, or null if not yet rated"
  },
  "overrides": {
    "perimeter_security": 70
  },
  "fixes": ["B1", "B2", "B4"]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `checklist_version` | string | yes | must match a loaded checklist (`v1` today) |
| `mode` | `"workbook"` or `"corrected"` | no, default `"workbook"` | `corrected` arrives this week |
| `facility` | object | yes | the Control Center inputs; ❓ or send `facility_id` once Ranadeep's database exists |
| `ratings` | object: check id → 0–5 or null | one of `ratings` / `answers` | ids in `PHY-PER-01` format; missing ids are treated as unrated |
| `answers` | object: check id → `{assessor_finding, client_claim, evidence_tag}` | one of `ratings` / `answers` | evidence format (see below); the tag rule picks one rating per check |
| `overrides` | object: parameter → 0–100 | no | lead-reviewer manual override (workbook "Manual" mode) |
| `fixes` | list of fix ids | no | corrected mode only. Omit to use the default set (`B1`, `B2`, `B4`). Options: `B1`, `B2`, `B3A`, `B3B`, `B4`, `B5` (see `docs/fixes_log.md`) |

---

## Response: `200 OK`

Example below is **real engine output** for Facility Alpha with every check rated 3.

```json
{
  "checklist_version": "v1",
  "mode": "workbook",
  "fixes_applied": [],
  "facility": { "name": "Facility Alpha" },

  "summary": {
    "trs": 40.0,
    "grade": "Moderate",
    "dominant_driver": "Physical"
  },

  "domains": {
    "physical": {
      "control_score": 60.0,
      "risk_score": 40.0,
      "weight": 0.35,
      "parameters": {
        "perimeter_security": 60.0,
        "surveillance_coverage": 60.0,
        "access_control": 60.0,
        "infrastructure_condition": 60.0,
        "guarding_monitoring": 60.0,
        "environmental_geo_risk": 60.0
      }
    },
    "cyber": {
      "control_score": 60.0,
      "risk_score": 40.0,
      "weight": 0.35,
      "parameters": {
        "vulnerability_severity": 60.0,
        "patch_compliance": 60.0,
        "attack_surface_exposure": 60.0,
        "identity_access": 60.0,
        "cloud_security": 60.0,
        "external_risk_rating": 60.0
      }
    },
    "operational": {
      "control_score": 60.0,
      "risk_score": 40.0,
      "weight": 0.30,
      "parameters": {
        "incident_response_time": 60.0,
        "sop_compliance": 60.0,
        "maintenance_discipline": 60.0,
        "workforce_readiness": 60.0,
        "vendor_dependency": 60.0,
        "business_continuity": 60.0
      }
    }
  },

  "financials": {
    "currency": "USD",
    "likelihood": 0.5131,
    "exposure_factor": 0.6525,
    "downtime_cost": 600000.00,
    "estimated_impact": 2100000.91,
    "expected_loss_value": 200878.65
  },

  "guidance": {
    "premium": "Standard pricing with targeted conditions",
    "deductible": "Standard deductible",
    "required_conditions": "IR drills, SOP compliance and BCP testing"
  },

  "completeness": {
    "rated": 107,
    "total": 107,
    "unrated_ids": []
  }
}
```

### Field meanings

| Field | Meaning | Range / format |
|---|---|---|
| `fixes_applied` | fix ids used for this result (empty in workbook mode) | list |
| `summary.control_score` | overall control strength = 100 − TRS (domain weights sum to 1) | 0–100, higher = better |
| `summary.trs` | Total Risk Score: weighted risk across 3 domains | 0–100, higher = riskier |
| `summary.grade` | TRS band: ≥75 Critical, ≥50 High, ≥25 Moderate, else Low | text |
| `summary.dominant_driver` | domain with highest risk score | Physical / Cyber / Operational |
| `domains.*.control_score` | strength of controls | 0–100, higher = better |
| `domains.*.risk_score` | 100 − control_score | 0–100, higher = riskier |
| `domains.*.parameters.*` | parameter control score | 0–100 |
| `financials.likelihood` | probability proxy | 0–1 (show as %) |
| `financials.exposure_factor` | exposure from threat, access, connectivity | 0–1 (show as %) |
| `financials.downtime_cost` | daily revenue × downtime days | USD |
| `financials.estimated_impact` | asset damage proxy + uplift, × criticality | USD |
| `financials.expected_loss_value` | ELV | USD |
| `guidance.*` | underwriting wording from TRS / driver | text |
| `completeness` | how many checks are rated (for a progress bar) | counts |
| `evidence` | `null` when `ratings` are sent; with `answers`: count per tag, `claims_used` (client claim used instead of a different finding), `missing` | object or null |

### Rounding

The engine keeps full precision internally (tests compare to 0.01). The API rounds only for output:
scores to 2 dp, likelihood/exposure to 4 dp, money to 2 dp.

---

## Errors: `422 Unprocessable Entity`

Engine errors return a message string:
```json
{ "detail": "unknown item ids: ['XXX-999']" }
```
Field validation errors (rating outside 0–5, missing facility field, value out of range) use FastAPI's standard format, a list of the fields that failed:
```json
{ "detail": [ { "loc": ["body", "ratings", "PHY-PER-01"], "msg": "Input should be less than or equal to 5", "type": "less_than_equal" } ] }
```

Raised for: unknown check id, rating outside 0–5, unknown override parameter, unknown checklist version, domain weights not summing to 1, missing or out-of-range facility fields, and an unknown fix id, `fixes` sent in workbook mode, or `B3A` and `B3B` together.

---

## Workbook vs corrected mode: Facility Alpha, all checks rated 3

| KPI | workbook | corrected (B1, B2, B4) | + B3A |
|---|---|---|---|
| TRS | 40.0 | 40.0 | 40.0 |
| Likelihood | 0.5131 | 0.5131 | 0.6405 |
| Impact | 2,100,000.91 | 2,940,000.00 | 2,940,000.00 |
| ELV | 200,878.65 | 984,305.39 | 1,228,703.18 |
| Required conditions | IR drills… | Perimeter hardening… | Perimeter hardening… |

All fixes are still pending approval by Harry / Sumit.

---

## Questions to agree with Nitheesh

1. ❓ **Live scoring**: will the screen call `/score` on every rating change? (Fine: the engine runs in milliseconds.) Or only on a "Calculate" button?
2. ❓ **Facility**: send the full facility object each time (above), or a `facility_id` once Ranadeep's database is ready?
3. ❓ **Partial ratings**: OK to send only the checks rated so far? Unrated checks currently count as 0, as in the workbook (see bug B5), so scores look worse until the checklist is finished. Should the screen show a warning until `completeness.rated == total`?
4. ❓ **Nesting**: is `domains.physical.parameters.perimeter_security` easy for the UI, or would a flat list be easier?
5. ❓ **Mode toggle**: does the UI need to show workbook vs corrected side by side, or just one?
6. ❓ **Labels**: the API returns ids and keys only; the screen takes display text from `checklist_v1.yaml`. Agreed?

---

## Evidence answers (v1.2)

Send `answers` instead of `ratings` to score from evidence. Each answer keeps both ratings; the tag decides which counts:

```json
"answers": {
  "PHY-PER-01": { "assessor_finding": 2, "client_claim": 5, "evidence_tag": "Client-supplied" },
  "PHY-PER-04": { "assessor_finding": null, "client_claim": null, "evidence_tag": "Missing" }
}
```

| Tag | Rating used |
|---|---|
| Verified, Observed, Document-based | assessor_finding |
| Client-supplied | client_claim |
| Unverified | the lower of the two |
| Missing | blank (how blanks count is fix B5, still undecided) |

Rule source: Vinay's confidence model proposal, section 1. Implemented in `rip_engine/evidence.py`.
Errors (422): unknown tag, Client-supplied without `client_claim`, a finding tag without `assessor_finding`, sending both `ratings` and `answers`, or neither.

Example datasets: `config/evidence_datasets/`. Weak evidence, corrected mode, blanks excluded (B5): TRS 25.33, Moderate, control 74.67, against Critical (control 21.80) on the assessor's findings alone.

**Not built yet:** a confidence score. It needs the evidence tag weights, which are not decided.
