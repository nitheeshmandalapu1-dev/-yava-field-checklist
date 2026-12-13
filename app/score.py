"""POST /score: thin FastAPI wrapper around app.scoring_service.score_payload().

Validation, reshaping and rounding live in app/scoring_service.py so the
field screens can call score_payload() and display exactly this output.
Request models are re-exported here for backwards-compatible imports.
"""
from fastapi import APIRouter, HTTPException

from app.scoring_service import (  # noqa: F401  (re-exported)
    CHECKLISTS,
    CONFIG_DIR,
    Answer,
    DomainWeights,
    Facility,
    Rating,
    ScorePayloadError,
    ScoreRequest,
    get_checklist,
    score_payload,
    to_engine_facility,
)

router = APIRouter()


@router.post("/score")
def post_score(req: ScoreRequest):
    try:
        return score_payload(req.model_dump())
    except ScorePayloadError as e:
        raise HTTPException(422, str(e)) from e
