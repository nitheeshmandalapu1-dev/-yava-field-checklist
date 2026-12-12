"""Tests for POST /score: the API must return the agreed JSON (docs/score_api.md)."""
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from app.main import app

CONFIG = Path(__file__).resolve().parent.parent / "config"
client = TestClient(app)


def alpha_request(rating=3):
    """Build a /score request for Facility Alpha from the config files."""
    checklist = yaml.safe_load((CONFIG / "checklist_v1.yaml").read_text(encoding="utf-8"))
    fac = yaml.safe_load((CONFIG / "facility_alpha.yaml").read_text(encoding="utf-8"))
    return {
        "checklist_version": "v1",
        "mode": "workbook",
        "facility": {**fac["asset"], **fac["exposure"], "domain_weights": fac["domain_weights"]},
        "ratings": {item["id"]: rating for item in checklist},
    }


def test_score_facility_alpha():
    res = client.post("/score", json=alpha_request())
    assert res.status_code == 200
    body = res.json()

    assert body["summary"] == {
        "trs": 40.0, "control_score": 60.0, "grade": "Moderate", "dominant_driver": "Physical",
    }
    assert body["domains"]["physical"]["control_score"] == 60.0
    assert body["domains"]["cyber"]["risk_score"] == 40.0
    assert body["domains"]["operational"]["parameters"]["business_continuity"] == 60.0
    assert body["financials"]["likelihood"] == 0.5131
    assert body["financials"]["exposure_factor"] == 0.6525
    assert body["financials"]["expected_loss_value"] == pytest.approx(200878.65, abs=0.01)
    assert body["guidance"]["premium"] == "Standard pricing with targeted conditions"
    assert body["completeness"] == {"rated": 107, "total": 107, "unrated_ids": []}


def test_response_has_all_agreed_sections():
    body = client.post("/score", json=alpha_request()).json()
    assert set(body) == {
        "checklist_version", "mode", "fixes_applied", "facility", "summary",
        "domains", "financials", "guidance", "completeness", "evidence",
    }
    assert body["evidence"] is None                      # ratings were sent, not answers
    assert body["summary"]["control_score"] == 60.0      # 100 - TRS


def test_partial_ratings_reported_in_completeness():
    req = alpha_request()
    req["ratings"]["PHY-PER-01"] = None
    del req["ratings"]["OPS-BUS-06"]
    body = client.post("/score", json=req).json()
    assert body["completeness"]["rated"] == 105
    assert body["completeness"]["unrated_ids"] == ["PHY-PER-01", "OPS-BUS-06"]


def test_rating_out_of_range_is_rejected():
    req = alpha_request()
    req["ratings"]["PHY-PER-01"] = 7
    assert client.post("/score", json=req).status_code == 422


def test_unknown_check_id_is_rejected():
    req = alpha_request()
    req["ratings"]["XXX-999"] = 3
    res = client.post("/score", json=req)
    assert res.status_code == 422
    assert "XXX-999" in res.json()["detail"]


def test_domain_weights_must_sum_to_one():
    req = alpha_request()
    req["facility"]["domain_weights"]["physical"] = 0.5
    assert client.post("/score", json=req).status_code == 422


def test_corrected_mode_default_fixes():
    req = alpha_request()
    req["mode"] = "corrected"
    body = client.post("/score", json=req).json()
    assert body["fixes_applied"] == ["B1", "B2", "B4"]
    assert body["financials"]["estimated_impact"] == 2940000.0
    assert body["financials"]["expected_loss_value"] == pytest.approx(984305.39, abs=0.01)


def test_corrected_mode_chosen_fixes():
    req = alpha_request()
    req["mode"] = "corrected"
    req["fixes"] = ["B1"]
    body = client.post("/score", json=req).json()
    assert body["fixes_applied"] == ["B1"]
    assert body["financials"]["expected_loss_value"] == pytest.approx(703075.58, abs=0.01)


def test_unknown_fix_is_rejected():
    req = alpha_request()
    req["mode"] = "corrected"
    req["fixes"] = ["B9"]
    assert client.post("/score", json=req).status_code == 422


def evidence_request(name="weak"):
    req = alpha_request()
    del req["ratings"]
    path = CONFIG / "evidence_datasets" / f"{name}_evidence.yaml"
    req["answers"] = yaml.safe_load(path.read_text(encoding="utf-8"))["answers"]
    req["mode"] = "corrected"
    return req


def test_score_with_evidence_answers():
    res = client.post("/score", json=evidence_request("weak"))
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["trs"] == pytest.approx(44.07, abs=0.01)
    assert body["summary"]["grade"] == "Moderate"
    assert body["evidence"]["tags"]["Client-supplied"] == 70
    assert body["evidence"]["claims_used"] == 70
    assert body["evidence"]["missing"] == 26
    assert body["completeness"]["rated"] == 81           # 107 - 26 Missing


def test_ratings_and_answers_together_rejected():
    req = evidence_request()
    req["ratings"] = alpha_request()["ratings"]
    assert client.post("/score", json=req).status_code == 422


def test_neither_ratings_nor_answers_rejected():
    req = alpha_request()
    del req["ratings"]
    assert client.post("/score", json=req).status_code == 422


def test_bad_evidence_tag_rejected():
    req = evidence_request()
    req["answers"]["PHY-PER-01"]["evidence_tag"] = "Guessed"
    assert client.post("/score", json=req).status_code == 422


def test_client_supplied_without_claim_rejected():
    req = evidence_request()
    req["answers"]["PHY-PER-01"]["client_claim"] = None   # weak PHY-PER-01 is Client-supplied
    res = client.post("/score", json=req)
    assert res.status_code == 422
    assert "client_claim" in res.json()["detail"]
