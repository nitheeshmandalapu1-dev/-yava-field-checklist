"""Golden test: Facility Alpha with every check rated 3 must match the workbook.

Expected values come from YAVA_Risk_Scoring_Engine.xlsx (Calculations sheet).
"""
from pathlib import Path

import pytest

from rip_engine import score
from rip_engine.loader import load_checklist, load_facility

CONFIG = Path(__file__).resolve().parent.parent / "config"
TOL = 0.01  # brief: every KPI must match the workbook within 0.01


@pytest.fixture
def alpha_result():
    checklist = load_checklist(CONFIG / "checklist_v1.yaml")
    facility = load_facility(CONFIG / "facility_alpha.yaml")
    ratings = {item["id"]: 3 for item in checklist}  # all 107 checks rated 3
    return score(ratings, checklist, facility, mode="workbook")


def test_checklist_has_107_items():
    checklist = load_checklist(CONFIG / "checklist_v1.yaml")
    assert len(checklist) == 107


def test_facility_alpha_scores(alpha_result):
    r = alpha_result
    # Control scores (Calculations B4:B6)
    assert r["control"]["physical"] == pytest.approx(60.0, abs=TOL)
    assert r["control"]["cyber"] == pytest.approx(60.0, abs=TOL)
    assert r["control"]["operational"] == pytest.approx(60.0, abs=TOL)
    # Risk scores (B7:B9)
    assert r["risk"]["physical"] == pytest.approx(40.0, abs=TOL)
    assert r["risk"]["cyber"] == pytest.approx(40.0, abs=TOL)
    assert r["risk"]["operational"] == pytest.approx(40.0, abs=TOL)
    # TRS and grade (B10:B11)
    assert r["trs"] == pytest.approx(40.0, abs=TOL)
    assert r["grade"] == "Moderate"


def test_facility_alpha_kpis(alpha_result):
    r = alpha_result
    assert r["likelihood"] == pytest.approx(0.5131, abs=TOL)            # B12
    assert r["exposure"] == pytest.approx(0.6525, abs=TOL)              # B13
    assert r["downtime_cost"] == pytest.approx(600000.0, abs=TOL)       # B14
    assert r["impact"] == pytest.approx(2100000.9135, abs=TOL)          # B15
    assert r["elv"] == pytest.approx(200878.65, abs=TOL)                # B16


def test_facility_alpha_text_outputs(alpha_result):
    r = alpha_result
    assert r["dominant_driver"] == "Physical"                           # B17
    assert r["premium_guidance"] == "Standard pricing with targeted conditions"  # B18
    assert r["deductible_guidance"] == "Standard deductible"            # B19
    assert r["required_conditions"] == "IR drills, SOP compliance and BCP testing"  # B20
