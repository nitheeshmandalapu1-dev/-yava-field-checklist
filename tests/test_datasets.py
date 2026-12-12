"""Three evidence datasets (strong, realistic, weak), each in workbook and corrected mode.

Ratings: config/datasets/<name>.yaml. Facility inputs: config/facility_alpha.yaml.
Expected values: the workbook (and a copy with fixes B1, B2, B4 typed in),
recalculated in LibreOffice with these exact ratings.
"""
from pathlib import Path

import pytest
import yaml

from rip_engine import score
from rip_engine.loader import load_checklist, load_facility

CONFIG = Path(__file__).resolve().parent.parent / "config"
TOL = 0.01

CHECKLIST = load_checklist(CONFIG / "checklist_v1.yaml")
ALPHA = load_facility(CONFIG / "facility_alpha.yaml")

COND_PHYSICAL = "Perimeter hardening, surveillance and access upgrades"
COND_CYBER = "Patching, MFA enforcement and exposure reduction"
COND_OPS = "IR drills, SOP compliance and BCP testing"

# Same in both modes: the fixes don't touch these.
SHARED = {
    "strong": {
        "risk": (7.2, 7.45, 12.4), "trs": 8.8475, "grade": "Low",
        "likelihood": 0.19558, "driver": "Operational",
        "premium": "Potential premium credit / preferred terms",
    },
    "realistic": {
        "risk": (28.9, 56.95, 39.6), "trs": 41.9275, "grade": "Moderate",
        "likelihood": 0.60606, "driver": "Cyber",
        "premium": "Standard pricing with targeted conditions",
    },
    "weak": {
        "risk": (73.1, 86.05, 80.8), "trs": 79.9425, "grade": "Critical",
        "likelihood": 0.9709, "driver": "Cyber",
        "premium": "Significant premium loading / possible restrictions",
    },
}

# Differ by mode: impact (B2), ELV (B1), required conditions (B4).
BY_MODE = {
    ("strong", "workbook"): (2100000.9135, 76569.57, COND_OPS),
    ("strong", "corrected"): (2940000.0, 375190.893, COND_OPS),
    ("realistic", "workbook"): (2100000.9135, 237272.49, COND_OPS),
    ("realistic", "corrected"): (2940000.0, 1162635.201, COND_CYBER),
    ("weak", "workbook"): (2100000.9135, 380107.35, COND_OPS),
    ("weak", "corrected"): (2940000.0, 1862526.015, COND_CYBER),
}


def load_dataset(name):
    data = yaml.safe_load((CONFIG / "datasets" / f"{name}.yaml").read_text(encoding="utf-8"))
    return data["ratings"]


@pytest.mark.parametrize("dataset,mode", sorted(BY_MODE))
def test_dataset_matches_workbook(dataset, mode):
    ratings = load_dataset(dataset)
    assert len(ratings) == 107
    r = score(ratings, CHECKLIST, ALPHA, mode=mode)
    exp = SHARED[dataset]
    impact, elv, conditions = BY_MODE[(dataset, mode)]

    phys, cyber, ops = exp["risk"]
    assert r["risk"]["physical"] == pytest.approx(phys, abs=TOL)
    assert r["risk"]["cyber"] == pytest.approx(cyber, abs=TOL)
    assert r["risk"]["operational"] == pytest.approx(ops, abs=TOL)
    assert r["trs"] == pytest.approx(exp["trs"], abs=TOL)
    assert r["grade"] == exp["grade"]
    assert r["likelihood"] == pytest.approx(exp["likelihood"], abs=TOL)
    assert r["dominant_driver"] == exp["driver"]
    assert r["premium_guidance"] == exp["premium"]
    assert r["impact"] == pytest.approx(impact, abs=TOL)
    assert r["elv"] == pytest.approx(elv, abs=TOL)
    assert r["required_conditions"] == conditions


def test_datasets_are_ordered_by_risk():
    trs = {d: score(load_dataset(d), CHECKLIST, ALPHA)["trs"] for d in SHARED}
    assert trs["strong"] < trs["realistic"] < trs["weak"]
