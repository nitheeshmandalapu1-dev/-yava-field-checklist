"""Likelihood, exposure, impact, ELV and text outputs (Calculations B12:B20).

Each function takes a `fixes` set. An empty set reproduces the workbook exactly,
bugs included. Fix ids match docs/fixes_log.md and rip_engine/fixes.py.
"""
from .loader import DOMAINS
from .scoring import band

DRIVER_NAMES = {"physical": "Physical", "cyber": "Cyber", "operational": "Operational"}


def likelihood(risk, ex, fixes=frozenset()):
    """B12.

    Workbook (bug B3): MIN(1, (0.4*cyber + 0.35*ops + 0.15*B11 + 0.1*B12) / 100 * B10)
      where B11 is the historical incident factor (about 1.0), used as a 0-100 score.
    Fix B3A: the two slots use threat (B12) and accessibility (B13).
    Fix B3B: as B3A, then also multiplied by the historical incident factor (B11).
    """
    if "B3A" in fixes or "B3B" in fixes:
        slot_a = ex["threat_environment_score"]
        slot_b = ex["external_accessibility_score"]
    else:
        slot_a = ex["historical_incident_factor"]
        slot_b = ex["threat_environment_score"]

    raw = 0.4 * risk["cyber"] + 0.35 * risk["operational"] + 0.15 * slot_a + 0.1 * slot_b
    value = raw / 100 * ex["criticality_factor"]
    if "B3B" in fixes:
        value *= ex["historical_incident_factor"]
    return min(1.0, value)


def exposure_factor(ex):
    """B13: (0.4*connectivity + 0.35*accessibility + 0.25*threat) / 100."""
    return (
        0.4 * ex["connectivity_exposure_score"]
        + 0.35 * ex["external_accessibility_score"]
        + 0.25 * ex["threat_environment_score"]
    ) / 100


def downtime_cost(ex):
    """B14: daily revenue at risk x downtime days."""
    return ex["daily_revenue_at_risk"] * ex["downtime_days"]


def impact(ex, exposure, downtime, fixes=frozenset()):
    """B15: (asset value x 3% + X) x criticality.

    Workbook (bug B2): X = exposure factor (B13), which adds about $0.65.
    Fix B2: X = downtime cost (B14).
    """
    added = downtime if "B2" in fixes else exposure
    return (ex["asset_value_at_risk"] * 0.03 + added) * ex["criticality_factor"]


def expected_loss_value(lik, exposure, downtime, imp, fixes=frozenset()):
    """B16.

    Workbook (bug B1): likelihood x downtime cost x exposure  (B12*B14*B13).
    Fix B1: likelihood x exposure x impact  (B12*B13*B15).
    """
    if "B1" in fixes:
        return lik * exposure * imp
    return lik * downtime * exposure


def dominant_driver(risk):
    """B17: domain with the highest risk. Ties go to the first in
    physical, cyber, operational order (Excel MATCH behaviour; B7 is pending)."""
    top = max(risk[d] for d in DOMAINS)
    for d in DOMAINS:
        if risk[d] == top:
            return DRIVER_NAMES[d]


def premium_guidance(trs):
    """B18."""
    return band(trs, (
        "Significant premium loading / possible restrictions",
        "Moderate premium loading and conditions precedent",
        "Standard pricing with targeted conditions",
        "Potential premium credit / preferred terms",
    ))


def deductible_guidance(trs):
    """B19."""
    return band(trs, (
        "Higher deductible and tight sublimits",
        "Moderate deductible increase",
        "Standard deductible",
        "Potential deductible flexibility",
    ))


def required_conditions(imp, driver, fixes=frozenset()):
    """B20: IF(X="Physical", ..., IF(X="Cyber", ..., ops text)).

    Workbook (bug B4): X = impact (B15), a number, so this always returns the ops text.
    Fix B4: X = dominant driver (B17).
    """
    value = driver if "B4" in fixes else imp
    if value == "Physical":
        return "Perimeter hardening, surveillance and access upgrades"
    if value == "Cyber":
        return "Patching, MFA enforcement and exposure reduction"
    return "IR drills, SOP compliance and BCP testing"
