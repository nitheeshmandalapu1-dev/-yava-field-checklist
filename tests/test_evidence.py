"""Evidence step: the tag rule picks one rating per check, then the engine scores it.

Datasets: config/evidence_datasets/ (Vinay, PR #5). Findings equal config/datasets/.
"""
from pathlib import Path

import pytest
import yaml

from rip_engine import score
from rip_engine.evidence import evidence_summary, rating_for, ratings_from_answers
from rip_engine.loader import load_checklist, load_facility

CONFIG = Path(__file__).resolve().parent.parent / "config"
TOL = 0.01

CHECKLIST = load_checklist(CONFIG / "checklist_v1.yaml")
ALPHA = load_facility(CONFIG / "facility_alpha.yaml")
APPROVED = ["B1", "B2", "B4"]


def load_answers(name):
    path = CONFIG / "evidence_datasets" / f"{name}_evidence.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))["answers"]


def run(name, b5=False):
    ratings = ratings_from_answers(load_answers(name))
    fixes = APPROVED + (["B5"] if b5 else [])
    return score(ratings, CHECKLIST, ALPHA, mode="corrected", fixes=fixes)


# ---------- the tag rule, one answer at a time ----------

@pytest.mark.parametrize("tag", ["Verified", "Observed", "Document-based"])
def test_finding_tags_use_assessor_finding(tag):
    answer = {"assessor_finding": 2, "client_claim": 5, "evidence_tag": tag}
    assert rating_for("X", answer) == 2


def test_client_supplied_uses_claim():
    answer = {"assessor_finding": 2, "client_claim": 5, "evidence_tag": "Client-supplied"}
    assert rating_for("X", answer) == 5


@pytest.mark.parametrize("finding,claim,expected", [(2, 5, 2), (4, 1, 1), (None, 3, 3), (3, None, 3)])
def test_unverified_uses_lower_of_the_two(finding, claim, expected):
    answer = {"assessor_finding": finding, "client_claim": claim, "evidence_tag": "Unverified"}
    assert rating_for("X", answer) == expected


@pytest.mark.parametrize("finding", [None, 3])
def test_missing_is_blank_even_if_a_finding_is_present(finding):
    answer = {"assessor_finding": finding, "client_claim": None, "evidence_tag": "Missing"}
    assert rating_for("X", answer) is None


@pytest.mark.parametrize("answer,message", [
    ({"assessor_finding": 3, "client_claim": 3, "evidence_tag": "Guessed"}, "unknown evidence_tag"),
    ({"assessor_finding": 3, "client_claim": None, "evidence_tag": "Client-supplied"}, "client_claim"),
    ({"assessor_finding": None, "client_claim": 3, "evidence_tag": "Verified"}, "assessor_finding"),
    ({"assessor_finding": None, "client_claim": None, "evidence_tag": "Unverified"}, "Unverified"),
])
def test_bad_answers_are_rejected(answer, message):
    with pytest.raises(ValueError, match=message):
        rating_for("X", answer)


# ---------- the three evidence datasets ----------

def test_evidence_findings_match_rating_datasets():
    for name in ("strong", "realistic", "weak"):
        base = yaml.safe_load((CONFIG / "datasets" / f"{name}.yaml").read_text(encoding="utf-8"))
        answers = load_answers(name)
        assert list(answers) == [i["id"] for i in CHECKLIST]
        assert {k: a["assessor_finding"] for k, a in answers.items()} == base["ratings"]


def test_strong_evidence_scores_like_strong_dataset():
    r = run("strong")                         # claims equal findings, nothing Missing
    assert r["trs"] == pytest.approx(8.8475, abs=TOL)
    assert r["grade"] == "Low"
    assert r["elv"] == pytest.approx(375190.893, abs=TOL)


@pytest.mark.parametrize("name,b5,trs,elv", [
    ("realistic", False, 40.4625, 1133764.0335),
    ("realistic", True, 37.622708, 1068886.188794),
    ("weak", False, 44.07, 1129399.78725),
    ("weak", True, 25.330726, 748993.043825),
])
def test_evidence_datasets(name, b5, trs, elv):
    r = run(name, b5)
    assert r["trs"] == pytest.approx(trs, abs=TOL)
    assert r["grade"] == "Moderate"
    assert r["dominant_driver"] == "Cyber"
    assert r["elv"] == pytest.approx(elv, abs=TOL)


def test_weak_evidence_looks_better_than_its_findings():
    """Slide 9: inflated claims make a weak site look safer (control up, TRS down)."""
    findings_only = {k: (None if a["evidence_tag"] == "Missing" else a["assessor_finding"])
                     for k, a in load_answers("weak").items()}
    on_findings = score(findings_only, CHECKLIST, ALPHA, mode="corrected", fixes=APPROVED + ["B5"])
    on_tags = run("weak", b5=True)
    assert on_findings["grade"] == "Critical"
    assert on_tags["grade"] == "Moderate"
    assert 100 - on_tags["trs"] > 100 - on_findings["trs"]     # control score rises
    assert on_tags["elv"] < on_findings["elv"]                 # expected loss falls


def test_evidence_summary_counts():
    s = evidence_summary(load_answers("weak"))
    assert s["tags"]["Client-supplied"] == 70
    assert s["tags"]["Unverified"] == 11
    assert s["missing"] == 26
    assert s["claims_used"] == 70
    assert sum(s["tags"].values()) == 107
