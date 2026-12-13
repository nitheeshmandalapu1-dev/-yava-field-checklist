import copy

import pytest
from fastapi.testclient import TestClient

from app import field
from app.main import app

SETUP = {
    "name": "Facility Alpha", "type": "Critical Infrastructure", "region": "Kenya",
    "asset_value_at_risk": "50000000", "daily_revenue_at_risk": "120000",
    "downtime_days": "5", "criticality_factor": "1.4",
    "historical_incident_factor": "1.0", "threat_environment_score": "65",
    "external_accessibility_score": "60", "connectivity_exposure_score": "70",
    "weight_physical": "0.35", "weight_cyber": "0.35", "weight_operational": "0.30",
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FIELD_DATA_DIR", str(tmp_path / "data"))
    return TestClient(app)


def create(client):
    r = client.post("/field/new", data=SETUP, follow_redirects=False)
    assert r.status_code == 303
    return r.headers["location"].split("/")[2]


def test_setup_validation(client):
    bad = dict(SETUP, weight_operational="0.20")
    r = client.post("/field/new", data=bad)
    assert r.status_code == 422
    assert "must sum to 1.0" in r.text
    bad = dict(SETUP, criticality_factor="3")
    assert client.post("/field/new", data=bad).status_code == 422


def test_all_107_checks_reachable_from_yaml(client):
    aid = create(client)
    items = field.checklist()
    assert len(items) == 107
    for item in items:
        r = client.get(f"/field/{aid}/check/{item['id']}")
        assert r.status_code == 200
        assert item["id"] in r.text and item["text"] in r.text
        assert len(r.content) < 200_000


def test_save_and_resume_after_new_client(client):
    aid = create(client)
    r = client.post(f"/field/{aid}/check/PHY-PER-01/save",
                    data={"assessor_finding": "3", "client_claim": "",
                          "evidence_tag": "Observed", "note": "Gate intact"},
                    headers={"HX-Request": "true"})
    assert r.status_code == 200 and "Saved" in r.text and "TRS" in r.text
    fresh = TestClient(app)  # close/reopen: new client, same server store
    r = fresh.get(f"/field/{aid}", follow_redirects=False)
    assert r.headers["location"] == f"/field/{aid}/check/PHY-PER-01"
    page = fresh.get(r.headers["location"]).text
    assert "Gate intact" in page and 'value="3"' in page


def test_incomplete_answer_flagged_and_unrated(client):
    aid = create(client)
    r = client.post(f"/field/{aid}/check/PHY-PER-01/save",
                    data={"assessor_finding": "5", "client_claim": "",
                          "evidence_tag": "Client-supplied", "note": ""},
                    headers={"HX-Request": "true"})
    assert "incomplete" in r.text
    a = field.load_assessment(aid)
    assert field.score_assessment(a)["incomplete_ids"] == ["PHY-PER-01"]


def test_photo_upload_and_delete(client):
    aid = create(client)
    r = client.post(f"/field/{aid}/check/PHY-PER-01/photo",
                    files={"photo": ("gate.jpg", b"\xff\xd8\xff\xe0fake-jpeg",
                                     "image/jpeg")},
                    headers={"HX-Request": "true"})
    assert r.status_code == 200 and "1 photo" in r.text
    name = field.load_assessment(aid)["answers"]["PHY-PER-01"]["photos"][0]
    assert client.get(f"/field/{aid}/photos/PHY-PER-01/{name}").status_code == 200
    r = client.post(f"/field/{aid}/check/PHY-PER-01/photo/{name}/delete",
                    headers={"HX-Request": "true"})
    assert "0 photo" in r.text


def test_summary_golden_all_threes(client):
    aid = create(client)
    a = field.load_assessment(aid)
    a["answers"] = {i["id"]: {"assessor_finding": 3, "client_claim": None,
                              "evidence_tag": "Observed", "note": "", "photos": []}
                    for i in field.checklist()}
    field.save_assessment(a)
    result = field.score_assessment(field.load_assessment(aid))
    assert result["summary"]["trs"] == pytest.approx(40.0)
    assert result["summary"]["grade"] == "Moderate"
    page = client.get(f"/field/{aid}/summary")
    assert page.status_code == 200
    assert "40.0" in page.text and "Moderate" in page.text
    assert "107/107 rated" in page.text
    assert len(page.content) < 200_000


def test_domains_and_list_page_size(client):
    aid = create(client)
    for url in ("/field", f"/field/{aid}/domains", f"/field/{aid}/summary"):
        r = client.get(url)
        assert r.status_code == 200 and len(r.content) < 200_000
    assert "unrated checks count as 0" in client.get(f"/field/{aid}/domains").text


def test_bottom_nav_and_api_links(client):
    aid = create(client)
    for url in ("/field", f"/field/{aid}/domains",
                f"/field/{aid}/check/PHY-PER-01", f"/field/{aid}/summary"):
        page = client.get(url).text
        assert "bottomnav" in page and "Backend API" in page
        for label in ("Assets", "API"):
            assert label in page
    page = client.get(f"/field/{aid}/domains").text
    for label in ("Domains", "Check", "Summary"):
        assert label in page
    assert "/field/api" in client.get("/field").text
    assert f"/field/api?assessment={aid}" in \
        client.get(f"/field/{aid}/summary").text


def test_api_showcase_page(client):
    r = client.get("/field/api")
    assert r.status_code == 200 and len(r.content) < 200_000
    for text in ("Backend API", "POST", "/score", "/health", "/docs",
                 "/openapi.json", "checklist_version", "workbook",
                 "Facility Alpha", "40.0", "Moderate", "422",
                 "Client-supplied", "assessor_finding"):
        assert text in r.text, text
    # stale assessment id shows the generic showcase, not a 404
    assert client.get("/field/api?assessment=nope123").status_code == 200


def test_api_showcase_current_assessment_curl(client):
    aid = create(client)
    client.post(f"/field/{aid}/check/PHY-PER-01/save",
                data={"assessor_finding": "3", "client_claim": "",
                      "evidence_tag": "Observed", "note": ""},
                headers={"HX-Request": "true"})
    page = client.get(f"/field/api?assessment={aid}")
    assert page.status_code == 200 and len(page.content) < 200_000
    assert "Facility Alpha" in page.text
    assert "1/107 rated" in page.text
    assert "curl -X POST http://localhost:8000/score" in page.text
    assert "PHY-PER-01" in page.text and "Observed" in page.text
    # cookie resume also finds the current assessment
    assert "Facility Alpha" in client.get("/field/api").text


def test_api_endpoints_still_work(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    payload = {"checklist_version": "v1", "mode": "workbook",
               "facility": {k: (float(v) if k not in
                                ("name", "type", "region") else v)
                            for k, v in SETUP.items()
                            if not k.startswith("weight_")},
               "ratings": {i["id"]: 3 for i in field.checklist()}}
    payload["facility"]["domain_weights"] = {
        "physical": 0.35, "cyber": 0.35, "operational": 0.30}
    body = client.post("/score", json=payload).json()
    assert body["summary"]["trs"] == pytest.approx(40.0)
    assert body["summary"]["grade"] == "Moderate"


def _all_threes(client):
    aid = create(client)
    a = field.load_assessment(aid)
    a["answers"] = {i["id"]: {"assessor_finding": 3, "client_claim": None,
                              "evidence_tag": "Observed", "note": "", "photos": []}
                    for i in field.checklist()}
    field.save_assessment(a)
    return aid, field.load_assessment(aid)


def test_field_score_matches_post_score_corrected_all_threes(client):
    """Screens must show exactly POST /score (corrected) via score_payload().

    This older copy's corrected golden is TRS 40 / Moderate /
    ELV 984305.39 / driver Physical. Prashanth's team-repo golden
    (ELV 1,228,703.18, driver "Tie") comes from the newer engine there and
    must not be hard-coded here.
    """
    aid, a = _all_threes(client)
    payload = field._assessment_payload(a)
    assert payload["mode"] == "corrected"
    assert len(payload["answers"]) == 107
    api = client.post("/score", json=payload)
    assert api.status_code == 200
    body = api.json()
    result = field.score_assessment(a)
    for section in ("summary", "domains", "financials", "guidance",
                    "completeness", "evidence"):
        assert result[section] == body[section], section
    assert result["mode"] == "corrected"
    assert result["summary"]["trs"] == pytest.approx(40.0)
    assert result["summary"]["grade"] == "Moderate"
    assert result["financials"]["expected_loss_value"] == pytest.approx(984305.39)
    assert result["summary"]["dominant_driver"] == "Physical"
    # API showcase curl/payload also sends corrected mode.
    page = client.get(f"/field/api?assessment={aid}").text
    assert '"mode": "corrected"' in page
    assert "984,305.39" in page


def test_incomplete_answers_omitted_missing_included(client):
    aid = create(client)
    a = field.load_assessment(aid)
    a["answers"] = {
        "PHY-PER-01": {"assessor_finding": 5, "client_claim": None,
                       "evidence_tag": "Client-supplied", "note": "", "photos": []},
        "PHY-PER-02": {"assessor_finding": None, "client_claim": None,
                       "evidence_tag": "Missing", "note": "", "photos": []},
    }
    field.save_assessment(a)
    payload = field._assessment_payload(field.load_assessment(aid))
    assert payload["mode"] == "corrected"
    assert set(payload["answers"]) == {"PHY-PER-02"}  # incomplete omitted
    result = field.score_assessment(field.load_assessment(aid))
    assert result["incomplete_ids"] == ["PHY-PER-01"]
    assert result["missing_ids"] == ["PHY-PER-02"]
    assert result["completeness"]["rated"] == 0


def test_untouched_assessment_shows_not_started(client):
    aid = create(client)
    for url in ("/field", f"/field/{aid}/domains", f"/field/{aid}/summary",
                f"/field/api?assessment={aid}",
                f"/field/{aid}/check/PHY-PER-01"):
        page = client.get(url)
        assert page.status_code == 200, url
        assert "Not started" in page.text, url
        assert "TRS 100" not in page.text, url
        assert "pill grade-critical" not in page.text, url  # asset type is "Critical Infrastructure"
    # Once one check is rated, the live TRS/grade appears.
    client.post(f"/field/{aid}/check/PHY-PER-01/save",
                data={"assessor_finding": "3", "client_claim": "",
                      "evidence_tag": "Observed", "note": ""},
                headers={"HX-Request": "true"})
    page = client.get(f"/field/{aid}/domains").text
    assert "TRS" in page and "1/107 rated" in page


def test_summary_shows_elv_and_required_conditions(client):
    aid, _ = _all_threes(client)
    page = client.get(f"/field/{aid}/summary").text
    assert "Expected loss value (ELV)" in page
    assert "984,305.39" in page
    assert "Required conditions:" in page
    assert "Perimeter hardening, surveillance and access upgrades" in page
    # This copy's engine provides no confidence; none is invented.
    assert "Confidence:" not in page


def test_summary_shows_confidence_when_score_payload_provides_it(client, monkeypatch):
    aid, _ = _all_threes(client)
    real = field.score_payload

    def with_confidence(payload):
        result = real(payload)
        result["evidence"] = {**(result["evidence"] or {}), "confidence": 0.87}
        return result

    monkeypatch.setattr(field, "score_payload", with_confidence)
    page = client.get(f"/field/{aid}/summary").text
    assert "Confidence:" in page and "0.87" in page


@pytest.mark.parametrize("filename", [
    "..", "../secret.txt", "..\\secret.txt", "a/b.jpg", "a\\b.jpg",
    ".hidden.jpg", "a..b.jpg", "photo name.jpg",
])
def test_photo_plain_name_guard(filename):
    with pytest.raises(field.HTTPException) as exc:
        field._photo_path("abc123", "PHY-PER-01", filename)
    assert exc.value.status_code == 404


@pytest.mark.parametrize("suffix", [
    "..%2F..%2Fsecret.txt", "..%5C..%5Csecret.txt", "%2E%2E",
    "a%2Fb.jpg", "..%2Fassessments%2Fx.json",
])
def test_photo_traversal_urls_rejected(client, suffix):
    aid = create(client)
    assert client.get(f"/field/{aid}/photos/PHY-PER-01/{suffix}").status_code == 404
    assert client.post(
        f"/field/{aid}/check/PHY-PER-01/photo/{suffix}/delete").status_code == 404
