"""Mixed-ratings test: 107 varied ratings, expected values from the workbook
recalculated in LibreOffice with these exact ratings typed in (Facility Alpha inputs).

All-3s can hide a wrong weight; varied ratings cannot.
"""
from pathlib import Path

import pytest

from rip_engine import score
from rip_engine.loader import load_checklist, load_facility

CONFIG = Path(__file__).resolve().parent.parent / "config"
TOL = 0.01

# Ratings in checklist order (PHY-PER-01 ... OPS-BUS-06)
RATINGS = [
    5, 2, 5, 0, 1, 1, 5, 0, 3, 0, 1, 5, 5, 1, 3, 1, 5, 0,
    1, 3, 0, 5, 0, 3, 0, 2, 4, 5, 2, 1, 4, 2, 1, 3, 5, 1,
    1, 0, 3, 4, 5, 5, 4, 4, 5, 4, 3, 2, 3, 1, 4, 4, 5, 4,
    4, 1, 1, 5, 2, 5, 2, 4, 5, 0, 1, 5, 5, 5, 4, 4, 1, 1,
    4, 4, 1, 0, 4, 4, 4, 5, 5, 0, 4, 5, 2, 1, 4, 0, 3, 4,
    2, 3, 5, 5, 4, 1, 2, 4, 5, 4, 2, 5, 4, 5, 5, 5, 3,
]


def test_mixed_ratings_match_workbook():
    checklist = load_checklist(CONFIG / "checklist_v1.yaml")
    facility = load_facility(CONFIG / "facility_alpha.yaml")
    ratings = {item["id"]: r for item, r in zip(checklist, RATINGS, strict=True)}
    r = score(ratings, checklist, facility, mode="workbook")

    assert r["control"]["physical"] == pytest.approx(47.1, abs=TOL)      # B4
    assert r["control"]["cyber"] == pytest.approx(63.1, abs=TOL)         # B5
    assert r["control"]["operational"] == pytest.approx(65.75, abs=TOL)  # B6
    assert r["trs"] == pytest.approx(41.705, abs=TOL)                    # B10
    assert r["grade"] == "Moderate"                                      # B11
    assert r["likelihood"] == pytest.approx(0.467565, abs=TOL)           # B12
    assert r["elv"] == pytest.approx(183051.6975, abs=TOL)               # B16
    assert r["dominant_driver"] == "Physical"                            # B17


def test_external_risk_rating_has_five_items():
    checklist = load_checklist(CONFIG / "checklist_v1.yaml")
    ext = [i for i in checklist if i["parameter"] == "external_risk_rating"]
    assert len(ext) == 5


def test_mixed_ratings_corrected_mode_match_corrected_workbook():
    """Same ratings, workbook copy with fixes B1, B2, B4 typed in (fixes log)."""
    checklist = load_checklist(CONFIG / "checklist_v1.yaml")
    facility = load_facility(CONFIG / "facility_alpha.yaml")
    ratings = {item["id"]: r for item, r in zip(checklist, RATINGS, strict=True)}
    r = score(ratings, checklist, facility, mode="corrected")

    assert r["trs"] == pytest.approx(41.705, abs=TOL)                    # B10
    assert r["likelihood"] == pytest.approx(0.467565, abs=TOL)           # B12
    assert r["impact"] == pytest.approx(2940000.0, abs=TOL)              # B15
    assert r["elv"] == pytest.approx(896953.31775, abs=TOL)              # B16
    assert r["required_conditions"] == (
        "Perimeter hardening, surveillance and access upgrades"          # B20
    )
