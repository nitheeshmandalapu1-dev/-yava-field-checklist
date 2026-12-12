"""POST /score: thin FastAPI wrapper around rip_engine.score().

All calculation happens in rip_engine. This file only:
  1. validates the request (pydantic models),
  2. converts it into the plain dicts the engine expects,
  3. reshapes and rounds the engine's output into the agreed JSON (docs/score_api.md).
"""
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, model_validator

from rip_engine import DOMAINS, score
from rip_engine.evidence import TAGS, evidence_summary, ratings_from_answers
from rip_engine.loader import load_checklist

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
CHECKLISTS = {"v1": "checklist_v1.yaml"}

router = APIRouter()


# ---------- request models ----------

class DomainWeights(BaseModel):
    physical: float = Field(ge=0, le=1)
    cyber: float = Field(ge=0, le=1)
    operational: float = Field(ge=0, le=1)


class Facility(BaseModel):
    name: str
    type: str | None = None
    region: str | None = None
    asset_value_at_risk: float = Field(ge=0)
    daily_revenue_at_risk: float = Field(ge=0)
    downtime_days: float = Field(ge=0)
    criticality_factor: float = Field(ge=1.0, le=2.0)
    historical_incident_factor: float = Field(ge=0.8, le=1.3)
    threat_environment_score: float = Field(ge=0, le=100)
    external_accessibility_score: float = Field(ge=0, le=100)
    connectivity_exposure_score: float = Field(ge=0, le=100)
    domain_weights: DomainWeights


Rating = Annotated[float | None, Field(ge=0, le=5)]


class Answer(BaseModel):
    """One evidence answer: both ratings are kept, the tag decides which counts."""
    assessor_finding: Rating = None
    client_claim: Rating = None
    evidence_tag: Literal[TAGS]


class ScoreRequest(BaseModel):
    checklist_version: str = "v1"
    mode: Literal["workbook", "corrected"] = "workbook"
    facility: Facility
    ratings: dict[str, Rating] | None = None   # send ratings ...
    answers: dict[str, Answer] | None = None   # ... or evidence answers, not both
    overrides: dict[str, Annotated[float, Field(ge=0, le=100)]] = {}
    fixes: list[str] | None = None  # corrected mode only; default = DEFAULT_CORRECTED

    @model_validator(mode="after")
    def ratings_or_answers(self):
        if (self.ratings is None) == (self.answers is None):
            raise ValueError("send exactly one of 'ratings' or 'answers'")
        return self


# ---------- helpers ----------

@lru_cache
def get_checklist(version):
    """Load each checklist file once and keep it in memory."""
    if version not in CHECKLISTS:
        raise HTTPException(422, f"unknown checklist_version {version!r}; expected one of {list(CHECKLISTS)}")
    return load_checklist(CONFIG_DIR / CHECKLISTS[version])


def to_engine_facility(f: Facility):
    """Convert the request's flat facility object into the engine's facility dict."""
    data = f.model_dump()
    return {
        "asset": {"name": data.pop("name"), "type": data.pop("type"), "region": data.pop("region")},
        "domain_weights": data.pop("domain_weights"),
        "exposure": data,
    }


def r2(x):
    return round(x, 2)


def r4(x):
    return round(x, 4)


# ---------- endpoint ----------

@router.post("/score")
def post_score(req: ScoreRequest):
    checklist = get_checklist(req.checklist_version)
    facility = to_engine_facility(req.facility)

    known_params = {i["parameter"] for i in checklist}
    bad_overrides = sorted(set(req.overrides) - known_params)
    if bad_overrides:
        raise HTTPException(422, f"unknown override parameters: {bad_overrides}")

    try:
        if req.answers is not None:
            answers = {k: a.model_dump() for k, a in req.answers.items()}
            ratings = ratings_from_answers(answers)  # tag rule picks one rating per check
        else:
            answers = None
            ratings = req.ratings
        r = score(
            ratings, checklist, facility,
            mode=req.mode, overrides=req.overrides, fixes=req.fixes,
        )
    except ValueError as e:  # unknown ids, weights not summing to 1, etc.
        raise HTTPException(422, str(e)) from e

    all_ids = [i["id"] for i in checklist]
    unrated = [i for i in all_ids if ratings.get(i) is None]
    weights = facility["domain_weights"]

    return {
        "checklist_version": req.checklist_version,
        "mode": r["mode"],
        "fixes_applied": r["fixes_applied"],
        "facility": {"name": req.facility.name},
        "summary": {
            "trs": r2(r["trs"]),
            "control_score": r2(100 - r["trs"]),
            "grade": r["grade"],
            "dominant_driver": r["dominant_driver"],
        },
        "domains": {
            d: {
                "control_score": r2(r["control"][d]),
                "risk_score": r2(r["risk"][d]),
                "weight": weights[d],
                "parameters": {p: r2(v) for p, v in r["parameters"][d].items()},
            }
            for d in DOMAINS
        },
        "financials": {
            "currency": "USD",
            "likelihood": r4(r["likelihood"]),
            "exposure_factor": r4(r["exposure"]),
            "downtime_cost": r2(r["downtime_cost"]),
            "estimated_impact": r2(r["impact"]),
            "expected_loss_value": r2(r["elv"]),
        },
        "guidance": {
            "premium": r["premium_guidance"],
            "deductible": r["deductible_guidance"],
            "required_conditions": r["required_conditions"],
        },
        "completeness": {
            "rated": len(all_ids) - len(unrated),
            "total": len(all_ids),
            "unrated_ids": unrated,
        },
        "evidence": evidence_summary(answers) if answers is not None else None,
    }
