from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.tutor.service import AskIn, SubmitIn, TutorService, public_quiz

router = APIRouter(tags=["tutor"])


def _svc(db: AsyncSession = Depends(get_db)) -> TutorService:
    return TutorService(db, get_llm())


def _out(c, reveal: bool = False) -> dict:
    return {
        "id": c.id,
        "task_key": c.task_key,
        "status": c.status,
        "score": c.score,
        "quiz": c.quiz if reveal else public_quiz(c.quiz),
        "grading": c.grading,
    }


@router.post("/interviews/{interview_id}/plan/tasks/{task_key}/quiz")
async def create_quiz(
    interview_id: str,
    task_key: str,
    user: CurrentUser = Depends(current_user),
    svc: TutorService = Depends(_svc),
):
    """Short quiz on a study task. Passing (≥70%) marks the task verified-done."""
    return _out(await svc.create_quiz(user.id, interview_id, task_key))


@router.post("/quizzes/{check_id}/submit")
async def submit_quiz(
    check_id: str,
    body: SubmitIn,
    user: CurrentUser = Depends(current_user),
    svc: TutorService = Depends(_svc),
):
    return _out(await svc.submit(user.id, check_id, body), reveal=True)


@router.post("/tutor/ask")
async def ask(
    body: AskIn, user: CurrentUser = Depends(current_user), svc: TutorService = Depends(_svc)
) -> dict:
    return {"reply": await svc.ask(user.id, body)}
