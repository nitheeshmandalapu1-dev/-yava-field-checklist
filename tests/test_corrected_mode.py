"""Corrected mode: one test per fix in docs/fixes_log.md.

Expected values come from a copy of the workbook with the fixes log's corrected
formulas typed in, recalculated in LibreOffice.
"""
from pathlib import Path

import pytest

from rip_engine import score
from rip_engine.fixes import DEFAULT_CORRECTED
from rip_engine.loader import load_checklist, load_facility

CONFIG = Path(__file__).resolve().parent.parent / "config"
TOL = 0.01

CHECKLIST = load_checklist(CONFIG / "checklist_v1.yaml")
ALPHA = load_facility(CONFIG / "facility_alpha.yaml")
ALL_THREES = {item["id"]: 3 for item in CHECKLIST}


def run(fixes=None, mode="corrected", ratings=ALL_THREES, facility=ALPHA):
    return score(ratings, CHECKLIST, facility, mode=mode, fixes=fixes)


# ---------- default corrected mode (B1 + B2 + B4) ----------

def test_default_corrected_fixes():
    assert DEFAULT_CORRECTED == ("B1", "B2", "B4")
    assert run()["fixes_applied"] == ["B1", "B2", "B4"]


def test_corrected_alpha_matches_corrected_workbook():
    r = run()
    assert r["trs"] == pytest.approx(40.0, abs=TOL)               # unchanged
    assert r["likelihood"] == pytest.approx(0.5131, abs=TOL)      # unchanged (B3 pending)
    assert r["impact"] == pytest.approx(2940000.0, abs=TOL)       # B2
    assert r["elv"] == pytest.approx(984305.385, abs=TOL)         # B1 + B2
    assert r["required_conditions"] == (
        "Perimeter hardening, surveillance and access upgrades"   # B4
    )


def test_workbook_mode_is_unchanged():
    r = run(mode="workbook")
    assert r["fixes_applied"] == []
    assert r["elv"] == pytest.approx(200878.65, abs=TOL)
    assert r["required_conditions"] == "IR drills, SOP compliance and BCP testing"


# ---------- each fix on its own ----------

def test_b1_only():
    r = run(fixes=["B1"])
    assert r["impact"] == pytest.approx(2100000.9135, abs=TOL)    # B2 off
    assert r["elv"] == pytest.approx(703075.58, abs=TOL)          # fixes log Issue 1


def test_b2_only():
    r = run(fixes=["B2"])
    assert r["impact"] == pytest.approx(2940000.0, abs=TOL)
    assert r["elv"] == pytest.approx(200878.65, abs=TOL)          # B1 off: ELV ignores impact


def test_b4_only():
    r = run(fixes=["B4"])
    assert r["dominant_driver"] == "Physical"                     # three-way tie (B7 pending)
    assert r["required_conditions"] == "Perimeter hardening, surveillance and access upgrades"


def test_b4_follows_cyber_driver():
    ratings = dict(ALL_THREES)
    for item in CHECKLIST:
        if item["domain"] == "cyber":
            ratings[item["id"]] = 1                               # cyber clearly riskiest
    r = run(fixes=["B4"], ratings=ratings)
    assert r["dominant_driver"] == "Cyber"
    assert r["required_conditions"] == "Patching, MFA enforcement and exposure reduction"


# ---------- options waiting for a methodology decision (off by default) ----------

def test_b3a_likelihood():
    r = run(fixes=["B1", "B2", "B3A", "B4"])
    assert r["likelihood"] == pytest.approx(0.6405, abs=TOL)      # fixes log Issue 3
    assert r["elv"] == pytest.approx(1228703.175, abs=TOL)


def test_b3b_uses_historical_factor_as_multiplier():
    facility = {**ALPHA, "exposure": {**ALPHA["exposure"], "historical_incident_factor": 1.2}}
    a = run(fixes=["B3A"], facility=facility)["likelihood"]
    b = run(fixes=["B3B"], facility=facility)["likelihood"]
    assert a == pytest.approx(0.6405, abs=TOL)
    assert b == pytest.approx(min(1.0, 0.6405 * 1.2), abs=TOL)


def test_b5_excludes_blank_ratings():
    # Perimeter security: weights 0.2, 0.2, 0.15, 0.15, 0.15, 0.15
    ratings = dict(ALL_THREES)
    ratings["PHY-PER-01"] = None                                  # one blank (weight 0.2)
    workbook = run(mode="workbook", ratings=ratings)["parameters"]["physical"]
    fixed = run(fixes=["B5"], ratings=ratings)["parameters"]["physical"]
    assert workbook["perimeter_security"] == pytest.approx(48.0, abs=TOL)  # 60 x 0.8 / 1.0
    assert fixed["perimeter_security"] == pytest.approx(60.0, abs=TOL)     # 60 x 0.8 / 0.8


def test_b5_all_blank_parameter_scores_zero():
    ratings = dict(ALL_THREES)
    for item in CHECKLIST:
        if item["parameter"] == "perimeter_security":
            ratings[item["id"]] = None
    fixed = run(fixes=["B5"], ratings=ratings)["parameters"]["physical"]
    assert fixed["perimeter_security"] == 0.0                     # flagged in fixes log


# ---------- input checks ----------

def test_unknown_fix_rejected():
    with pytest.raises(ValueError, match="unknown fixes"):
        run(fixes=["B9"])


def test_b3a_and_b3b_together_rejected():
    with pytest.raises(ValueError, match="B3A or B3B"):
        run(fixes=["B3A", "B3B"])


def test_fixes_not_allowed_in_workbook_mode():
    with pytest.raises(ValueError, match="corrected"):
        run(mode="workbook", fixes=["B1"])
