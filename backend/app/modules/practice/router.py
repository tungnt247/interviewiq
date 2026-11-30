from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.practice.service import AnswerIn, DrillIn, PracticeService, RetakeIn

router = APIRouter(tags=["practice"])


def _svc(db: AsyncSession = Depends(get_db)) -> PracticeService:
    return PracticeService(db, get_llm())


def _retake_out(r) -> dict:
    return {
        "id": r.id,
        "question_id": r.question_id,
        "answer": r.answer,
        "previous_score": r.previous_score,
        "score": r.score,
        "result": r.result,
        "created_at": r.created_at.isoformat(),
    }


def _drill_out(d) -> dict:
    return {
        "id": d.id,
        "day": d.day,
        "domain": d.domain,
        "language": d.language,
        "status": d.status,
        "items": d.items,
    }


@router.post("/interviews/{interview_id}/questions/{question_id}/retake")
async def retake(
    interview_id: str,
    question_id: str,
    body: RetakeIn,
    user: CurrentUser = Depends(current_user),
    svc: PracticeService = Depends(_svc),
):
    """Re-answer one question; scored with the same rubric, returns before/after."""
    return _retake_out(await svc.retake(user.id, interview_id, question_id, body))


@router.get("/interviews/{interview_id}/retakes")
async def list_retakes(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: PracticeService = Depends(_svc),
):
    return [_retake_out(r) for r in await svc.retakes(user.id, interview_id)]


@router.get("/skills")
async def skills(
    domain: str | None = None,
    today: str | None = Query(None),
    user: CurrentUser = Depends(current_user),
    svc: PracticeService = Depends(_svc),
):
    """Mastery per competency (estimate ± uncertainty, trend), reviews due, drill streak."""
    return await svc.skills(user.id, domain, today)


@router.post("/drills/today")
async def drill_today(
    body: DrillIn, user: CurrentUser = Depends(current_user), svc: PracticeService = Depends(_svc)
):
    """Idempotent per user-local day: due reviews + new questions on the weakest skill."""
    return _drill_out(await svc.today(user.id, body))


@router.get("/drills/{drill_id}")
async def get_drill(
    drill_id: str, user: CurrentUser = Depends(current_user), svc: PracticeService = Depends(_svc)
):
    return _drill_out(await svc.get_drill(user.id, drill_id))


@router.post("/drills/{drill_id}/items/{idx}/answer")
async def answer(
    drill_id: str,
    idx: int,
    body: AnswerIn,
    user: CurrentUser = Depends(current_user),
    svc: PracticeService = Depends(_svc),
):
    return _drill_out(await svc.answer(user.id, drill_id, idx, body))
