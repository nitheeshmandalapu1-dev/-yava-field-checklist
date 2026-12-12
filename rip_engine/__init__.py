"""rip_engine: YAVA Risk Scoring Engine as a pure Python package.

Plain data in, plain data out. No web or database code here; the FastAPI
/score endpoint in app/ is a thin wrapper around score().
"""
from . import fixes as fix_switches
from . import kpis
from .loader import DOMAINS
from .scoring import (
    control_scores,
    parameter_scores,
    risk_grade,
    risk_scores,
    total_risk_score,
)

MODES = ("workbook", "corrected")


def score(ratings, checklist, facility, mode="workbook", overrides=None, fixes=None):
    """Score one facility.

    ratings:   {item_id: rating 0-5 or None}
    checklist: list from load_checklist()
    facility:  dict from load_facility()
    mode:      "workbook" (exact copy, bugs included) or "corrected"
    overrides: optional {parameter_name: 0-100} manual overrides
    fixes:     optional list of fix ids for corrected mode (default: DEFAULT_CORRECTED)
    """
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}; expected one of {MODES}")
    applied = fix_switches.resolve(mode, fixes)
    _check_ratings(ratings, checklist)
    _check_domain_weights(facility["domain_weights"])  # fix B6, always on

    ex = facility["exposure"]
    params = parameter_scores(ratings, checklist, exclude_blanks="B5" in applied)
    control = control_scores(params, overrides)
    risk = risk_scores(control)
    trs = total_risk_score(risk, facility["domain_weights"])

    lik = kpis.likelihood(risk, ex, applied)
    exp = kpis.exposure_factor(ex)
    down = kpis.downtime_cost(ex)
    imp = kpis.impact(ex, exp, down, applied)
    driver = kpis.dominant_driver(risk)

    return {
        "mode": mode,
        "fixes_applied": sorted(applied),
        "parameters": {
            domain: {p: v["score"] for (d, p), v in params.items() if d == domain}
            for domain in DOMAINS
        },
        "control": control,
        "risk": risk,
        "trs": trs,
        "grade": risk_grade(trs),
        "likelihood": lik,
        "exposure": exp,
        "downtime_cost": down,
        "impact": imp,
        "elv": kpis.expected_loss_value(lik, exp, down, imp, applied),
        "dominant_driver": driver,
        "premium_guidance": kpis.premium_guidance(trs),
        "deductible_guidance": kpis.deductible_guidance(trs),
        "required_conditions": kpis.required_conditions(imp, driver, applied),
    }


def _check_domain_weights(weights):
    total = sum(weights[d] for d in DOMAINS)
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"domain_weights sum to {total}, not 1.0")


def _check_ratings(ratings, checklist):
    known = {item["id"] for item in checklist}
    unknown = set(ratings) - known
    if unknown:
        raise ValueError(f"unknown item ids: {sorted(unknown)}")
    for item_id, r in ratings.items():
        if r is not None and not (0 <= r <= 5):
            raise ValueError(f"{item_id}: rating {r} is outside 0-5")
