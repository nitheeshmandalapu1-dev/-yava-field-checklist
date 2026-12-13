"""Field checklist screens (Stint 1): FastAPI + Jinja + HTMX.

Persistence is a server-side JSON store until Ranadeep's database/login lands.
Live scoring goes through app.scoring_service.score_payload() — the same
code path as POST /score — instead of calling rip_engine directly or
HTTP-looping back into this app, so the screens display exactly the
POST /score result (result["summary"], result["financials"], ...).
Screens send mode="corrected" (approved fixes). In this copy corrected
mode's default fixes are B1/B2/B4; blank/unrated checks still count as 0
(fix B5 is not a default here), and the screens say so.

The /field routes are open for the demo; they must go behind Ranadeep's
access control before real data is entered.
"""
import json
import os
import re
import threading
import uuid
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.scoring_service import score_payload
from rip_engine import DOMAINS
from rip_engine.evidence import TAGS
from rip_engine.loader import load_checklist

BASE = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE / "config"
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
router = APIRouter(prefix="/field", tags=["field"])
_lock = threading.Lock()

DEFAULT_FACILITY = {
    "name": "", "type": "", "region": "",
    "asset_value_at_risk": 50000000, "daily_revenue_at_risk": 120000,
    "downtime_days": 5, "criticality_factor": 1.4,
    "historical_incident_factor": 1.0, "threat_environment_score": 65,
    "external_accessibility_score": 60, "connectivity_exposure_score": 70,
    "domain_weights": {"physical": 0.35, "cyber": 0.35, "operational": 0.30},
}
NUMERIC = {
    "asset_value_at_risk": (0, None), "daily_revenue_at_risk": (0, None),
    "downtime_days": (0, None), "criticality_factor": (1.0, 2.0),
    "historical_incident_factor": (0.8, 1.3),
    "threat_environment_score": (0, 100),
    "external_accessibility_score": (0, 100),
    "connectivity_exposure_score": (0, 100),
}
CLAIM_TAGS = {"Client-supplied", "Unverified"}


def data_dir():
    return Path(os.environ.get("FIELD_DATA_DIR", BASE / "data"))


@lru_cache
def checklist():
    return load_checklist(CONFIG_DIR / "checklist_v1.yaml")


def check_by_id(check_id):
    for i, item in enumerate(checklist()):
        if item["id"] == check_id:
            return i, item
    raise HTTPException(404, f"unknown check {check_id}")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- JSON store ----------
def _path(aid):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", aid or ""):
        raise HTTPException(404, "assessment not found")
    return data_dir() / "assessments" / f"{aid}.json"


def create_assessment(facility=None):
    aid = uuid.uuid4().hex[:12]
    a = {"id": aid, "created_at": now(), "updated_at": now(),
         "last_check_id": None,
         "facility": facility or json.loads(json.dumps(DEFAULT_FACILITY)),
         "answers": {}}
    save_assessment(a)
    return a


def save_assessment(a):
    a["updated_at"] = now()
    p = _path(a["id"])
    with _lock:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(a, indent=2), encoding="utf-8")
        tmp.replace(p)
    return a


def load_assessment(aid):
    p = _path(aid)
    if not p.exists():
        raise HTTPException(404, "assessment not found")
    return json.loads(p.read_text(encoding="utf-8"))


def list_assessments():
    d = data_dir() / "assessments"
    if not d.exists():
        return []
    out = []
    for p in d.glob("*.json"):
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (ValueError, OSError):
            continue
    return sorted(out, key=lambda a: a.get("updated_at", ""), reverse=True)


# ---------- scoring ----------
def is_complete(ans):
    if not ans or ans.get("evidence_tag") not in TAGS:
        return False
    tag = ans["evidence_tag"]
    if tag == "Missing":
        return True
    if tag in CLAIM_TAGS:
        return ans.get("client_claim") is not None
    return ans.get("assessor_finding") is not None


def _facility_payload(f):
    return {k: f.get(k) for k in
            ("name", "type", "region", *NUMERIC, "domain_weights")}


def _assessment_payload(a):
    """POST /score payload (evidence `answers`, corrected mode) for an assessment.

    Only complete answers are sent, so incomplete saved answers count as
    unrated; Missing-tag answers are complete and are included (they score
    as blank/unrated, per the evidence tag rule).
    """
    answers = {
        cid: {"assessor_finding": ans.get("assessor_finding"),
              "client_claim": ans.get("client_claim"),
              "evidence_tag": ans.get("evidence_tag")}
        for cid, ans in a["answers"].items() if is_complete(ans)
    }
    return {"checklist_version": "v1", "mode": "corrected",
            "facility": _facility_payload(a["facility"]), "answers": answers}


def _confidence(result):
    """Confidence if score_payload provides it (team repo), else None.

    This copy's engine does not build confidence yet, so nothing is
    invented here; the summary only displays it when present.
    """
    for holder in (result, result.get("summary") or {},
                   result.get("evidence") or {}):
        if isinstance(holder, dict) and holder.get("confidence") is not None:
            return holder["confidence"]
    return None


def score_assessment(a):
    """Score via score_payload(); result is the POST /score response dict.

    Extra UI-only keys: incomplete_ids (saved but not scoreable yet),
    missing_ids, evidence_counts (all saved tags, for the chips), and
    confidence (only when score_payload returns one).
    """
    result = score_payload(_assessment_payload(a))
    result["incomplete_ids"] = [
        i["id"] for i in checklist()
        if a["answers"].get(i["id"]) and not is_complete(a["answers"][i["id"]])]
    result["missing_ids"] = [i for i, ans in a["answers"].items()
                             if ans.get("evidence_tag") == "Missing"]
    result["evidence_counts"] = {t: Counter(
        ans.get("evidence_tag") for ans in a["answers"].values()).get(t, 0)
        for t in TAGS}
    confidence = _confidence(result)
    if confidence is not None:
        result["confidence"] = confidence
    return result


def progress(a):
    done = {i for i, ans in a["answers"].items() if is_complete(ans)}
    return done


def grouped(a, result):
    done = progress(a)
    domains = OrderedDict()
    for item in checklist():
        d = domains.setdefault(item["domain"], OrderedDict())
        p = d.setdefault(item["parameter"], {"items": [], "done": 0})
        p["items"].append(item)
        if item["id"] in done:
            p["done"] += 1
    out = []
    for domain in DOMAINS:
        params = []
        d_done = d_total = 0
        for name, p in domains.get(domain, {}).items():
            d_done += p["done"]; d_total += len(p["items"])
            params.append({"name": name, "label": name.replace("_", " ").title(),
                           "done": p["done"], "total": len(p["items"]),
                           "first_id": p["items"][0]["id"],
                           "score": result["domains"][domain]["parameters"][name]})
        out.append({"name": domain, "label": domain.title(), "params": params,
                    "done": d_done, "total": d_total,
                    "control": result["domains"][domain]["control_score"],
                    "risk": result["domains"][domain]["risk_score"]})
    return out


def ctx(request, a=None, **kw):
    c = {"request": request, "assessment": a, "tags": TAGS}
    if a is not None:
        try:
            c["result"] = score_assessment(a)
        except Exception:
            c["result"] = None
        c["done_count"] = len(progress(a))
    c.update(kw)
    return c


def resume_response(a, url):
    r = RedirectResponse(url, status_code=303)
    r.set_cookie("field_assessment", a["id"], max_age=60 * 60 * 24 * 30,
                 httponly=True, samesite="lax")
    return r


# ---------- screens ----------
@router.get("", response_class=HTMLResponse)
def asset_list(request: Request):
    items = []
    for a in list_assessments():
        try:
            r = score_assessment(a)
        except Exception:
            r = None
        items.append({"a": a, "result": r, "done": len(progress(a)),
                      "total": len(checklist())})
    resume_id = request.cookies.get("field_assessment")
    return templates.TemplateResponse(request, "field/list.html",
                                      ctx(request, items=items, resume_id=resume_id))


@router.get("/new", response_class=HTMLResponse)
def new_setup(request: Request):
    a = {"id": "new", "facility": json.loads(json.dumps(DEFAULT_FACILITY)),
         "answers": {}}
    return templates.TemplateResponse(request, "field/setup.html",
                                      ctx(request, a, errors=[], is_new=True))


def parse_facility(form):
    errors, f = [], {"name": form.get("name", "").strip(),
                     "type": form.get("type", "").strip(),
                     "region": form.get("region", "").strip()}
    if not f["name"]:
        errors.append("Asset name is required.")
    for key, (lo, hi) in NUMERIC.items():
        try:
            v = float(form.get(key, ""))
        except (TypeError, ValueError):
            errors.append(f"{key.replace('_', ' ')} must be a number.")
            v = DEFAULT_FACILITY[key]
        if v < lo or (hi is not None and v > hi):
            errors.append(f"{key.replace('_', ' ')} must be between {lo} and {hi}.")
        f[key] = v
    weights = {}
    for d in DOMAINS:
        try:
            weights[d] = float(form.get(f"weight_{d}", ""))
        except (TypeError, ValueError):
            errors.append(f"{d} weight must be a number.")
            weights[d] = DEFAULT_FACILITY["domain_weights"][d]
        if not 0 <= weights[d] <= 1:
            errors.append(f"{d} weight must be between 0 and 1.")
    if abs(sum(weights.values()) - 1.0) > 1e-6:
        errors.append(f"Domain weights must sum to 1.0 (currently {sum(weights.values()):.4f}).")
    f["domain_weights"] = weights
    return f, errors


@router.post("/new")
async def create_from_setup(request: Request):
    form = await request.form()
    facility, errors = parse_facility(form)
    if errors:
        a = {"id": "new", "facility": facility, "answers": {}}
        return templates.TemplateResponse(
            request, "field/setup.html", ctx(request, a, errors=errors, is_new=True),
            status_code=422)
    a = create_assessment(facility)
    return resume_response(a, f"/field/{a['id']}/domains")


# ---------- backend API showcase ----------
def _example_request():
    """Facility Alpha example, ratings truncated for display."""
    try:
        data = json.loads(
            (CONFIG_DIR / "example_request_alpha.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {"facility": dict(DEFAULT_FACILITY, name="Facility Alpha"),
                "ratings": {}}
    ratings = data.get("ratings") or {}
    shown = dict(list(ratings.items())[:3])
    shown["..."] = "one entry per check id, 0 to 5, or null if not yet rated"
    return {"checklist_version": "v1", "mode": "corrected",
            "facility": data.get("facility"), "ratings": shown}


@router.get("/api", response_class=HTMLResponse)
def api_showcase(request: Request, assessment: str | None = None):
    """Presentable Backend API page for Prashanth: contract, examples, links.

    Registered before /{aid} so "api" is never read as an assessment id.
    The current assessment comes from ?assessment=<id> or the resume cookie;
    a stale/unknown id simply shows the generic showcase.
    """
    aid = assessment or request.cookies.get("field_assessment")
    a = None
    if aid:
        try:
            a = load_assessment(aid)
        except HTTPException:
            a = None
    payload = _assessment_payload(a) if a else None
    curl = None
    if payload is not None:
        body = json.dumps(payload).replace("'", "'\\''")
        curl = ("curl -X POST http://localhost:8000/score \\\n"
                "  -H 'Content-Type: application/json' \\\n"
                f"  -d '{body}'")
    c = ctx(
        request, a,
        health={"status": "ok"},
        checklist_total=len(checklist()),
        example_request=json.dumps(_example_request(), indent=2),
        payload_json=json.dumps(payload, indent=2) if payload else None,
        curl=curl,
        tag_rules=[
            ("Verified / Observed / Document-based", "assessor_finding"),
            ("Client-supplied", "client_claim"),
            ("Unverified", "the lower of the two"),
            ("Missing", "blank (unrated)"),
        ],
    )
    resp = templates.TemplateResponse(request, "field/api.html", c)
    if a:
        resp.set_cookie("field_assessment", a["id"],
                        max_age=60 * 60 * 24 * 30,
                        httponly=True, samesite="lax")
    return resp


@router.get("/{aid}")
def resume(aid: str):
    a = load_assessment(aid)
    if a.get("last_check_id"):
        return resume_response(a, f"/field/{aid}/check/{a['last_check_id']}")
    return resume_response(a, f"/field/{aid}/domains")


@router.get("/{aid}/setup", response_class=HTMLResponse)
def setup(request: Request, aid: str):
    return templates.TemplateResponse(request, "field/setup.html",
                                      ctx(request, load_assessment(aid),
                                          errors=[], is_new=False))


@router.post("/{aid}/setup")
async def save_setup(request: Request, aid: str):
    a = load_assessment(aid)
    facility, errors = parse_facility(await request.form())
    if errors:
        a["facility"] = facility
        return templates.TemplateResponse(
            request, "field/setup.html", ctx(request, a, errors=errors, is_new=False),
            status_code=422)
    a["facility"] = facility
    save_assessment(a)
    return resume_response(a, f"/field/{aid}/domains")


@router.get("/{aid}/domains", response_class=HTMLResponse)
def domains(request: Request, aid: str):
    a = load_assessment(aid)
    c = ctx(request, a)
    c["domains"] = grouped(a, c["result"])
    resp = templates.TemplateResponse(request, "field/domains.html", c)
    resp.set_cookie("field_assessment", aid, max_age=60 * 60 * 24 * 30,
                    httponly=True, samesite="lax")
    return resp


def _num(v):
    if v is None or v == "":
        return None
    v = float(v)
    if not 0 <= v <= 5:
        raise HTTPException(422, "rating must be between 0 and 5")
    return v


@router.get("/{aid}/check/{check_id}", response_class=HTMLResponse)
def check_screen(request: Request, aid: str, check_id: str):
    a = load_assessment(aid)
    idx, item = check_by_id(check_id)
    a["last_check_id"] = check_id
    save_assessment(a)
    items = checklist()
    same = [i for i in items if i["domain"] == item["domain"]
            and i["parameter"] == item["parameter"]]
    ans = a["answers"].get(check_id, {"assessor_finding": None,
                                      "client_claim": None, "evidence_tag": None,
                                      "note": "", "photos": []})
    c = ctx(request, a, item=item, answer=ans, idx=idx, total=len(items),
            param_pos=same.index(item) + 1, param_total=len(same),
            prev_id=items[idx - 1]["id"] if idx else None,
            next_id=items[idx + 1]["id"] if idx + 1 < len(items) else None,
            complete=is_complete(ans) if ans.get("evidence_tag") else False,
            started=bool(a["answers"].get(check_id)))
    resp = templates.TemplateResponse(request, "field/check.html", c)
    resp.set_cookie("field_assessment", aid, max_age=60 * 60 * 24 * 30,
                    httponly=True, samesite="lax")
    return resp


@router.post("/{aid}/check/{check_id}/save")
async def save_check(request: Request, aid: str, check_id: str):
    a = load_assessment(aid)
    check_by_id(check_id)
    form = await request.form()
    ans = a["answers"].setdefault(check_id, {"assessor_finding": None,
                                             "client_claim": None,
                                             "evidence_tag": None, "note": "",
                                             "photos": []})
    if "assessor_finding" in form:
        ans["assessor_finding"] = _num(form.get("assessor_finding"))
    if "client_claim" in form:
        ans["client_claim"] = _num(form.get("client_claim"))
    if "evidence_tag" in form:
        tag = form.get("evidence_tag") or None
        if tag is not None and tag not in TAGS:
            raise HTTPException(422, "unknown evidence tag")
        ans["evidence_tag"] = tag
    if "note" in form:
        ans["note"] = form.get("note", "")
    ans["updated_at"] = now()
    a["last_check_id"] = check_id
    save_assessment(a)
    if request.headers.get("hx-request"):
        return templates.TemplateResponse(
            request, "field/_saved.html",
            ctx(request, a, item=check_by_id(check_id)[1], answer=ans,
                complete=is_complete(ans)))
    return RedirectResponse(f"/field/{aid}/check/{check_id}", status_code=303)


def photo_dir(aid, check_id):
    check_by_id(check_id)
    return data_dir() / "photos" / aid / check_id


@router.post("/{aid}/check/{check_id}/photo")
async def upload_photo(request: Request, aid: str, check_id: str,
                       photo: UploadFile = File(...)):
    a = load_assessment(aid)
    check_by_id(check_id)
    if not (photo.content_type or "").startswith("image/"):
        raise HTTPException(422, "photo must be an image")
    data = await photo.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(422, "photo is too large (max 10 MB after shrinking)")
    ext = Path(photo.filename or "photo.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        ext = ".jpg"
    name = f"{uuid.uuid4().hex[:12]}{ext}"
    d = photo_dir(aid, check_id)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(data)
    ans = a["answers"].setdefault(check_id, {"assessor_finding": None,
                                             "client_claim": None,
                                             "evidence_tag": None, "note": "",
                                             "photos": []})
    ans.setdefault("photos", []).append(name)
    a["last_check_id"] = check_id
    save_assessment(a)
    if request.headers.get("hx-request"):
        return templates.TemplateResponse(
            request, "field/_photos.html", ctx(request, a, answer=ans,
                                               check_id=check_id))
    return RedirectResponse(f"/field/{aid}/check/{check_id}", status_code=303)


_PLAIN_PHOTO_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def _photo_path(aid, check_id, filename):
    """Resolve a photo filename, accepting plain names only.

    Rejects anything with '/', '\\' or '..' (and any other non-plain name)
    and guarantees the resolved path stays inside the photo directory, so
    the URL filename cannot be used to read/delete other files.
    """
    if (not filename or "/" in filename or "\\" in filename
            or ".." in filename
            or not _PLAIN_PHOTO_NAME.fullmatch(filename)):
        raise HTTPException(404, "photo not found")
    d = photo_dir(aid, check_id).resolve()
    p = (d / filename).resolve()
    if p.parent != d:
        raise HTTPException(404, "photo not found")
    return p


@router.post("/{aid}/check/{check_id}/photo/{filename}/delete")
def delete_photo(request: Request, aid: str, check_id: str, filename: str):
    a = load_assessment(aid)
    p = _photo_path(aid, check_id, filename)
    if p.exists():
        p.unlink()
    ans = a["answers"].get(check_id, {})
    if filename in ans.get("photos", []):
        ans["photos"].remove(filename)
    save_assessment(a)
    if request.headers.get("hx-request"):
        return templates.TemplateResponse(
            request, "field/_photos.html", ctx(request, a, answer=ans,
                                               check_id=check_id))
    return RedirectResponse(f"/field/{aid}/check/{check_id}", status_code=303)


@router.get("/{aid}/photos/{check_id}/{filename}")
def serve_photo(aid: str, check_id: str, filename: str):
    load_assessment(aid)
    p = _photo_path(aid, check_id, filename)
    if not p.exists():
        raise HTTPException(404, "photo not found")
    return FileResponse(p)


@router.get("/{aid}/summary", response_class=HTMLResponse)
def summary(request: Request, aid: str):
    a = load_assessment(aid)
    c = ctx(request, a)
    c["domains"] = grouped(a, c["result"])
    by_id = {i["id"]: i for i in checklist()}
    c["unrated"] = [by_id[i] for i in c["result"]["completeness"]["unrated_ids"]]
    return templates.TemplateResponse(request, "field/summary.html", c)
