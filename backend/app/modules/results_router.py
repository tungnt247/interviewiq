"""Read endpoints for post-interview results (evaluation + learning plan)."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.llm.factory import get_llm
from app.modules.evaluation.schemas import EvaluationOut
from app.modules.evaluation.service import EvaluationService
from app.modules.learning.schemas import LearningPlanOut
from app.modules.learning.service import LearningService

router = APIRouter(prefix="/interviews", tags=["results"])


@router.get("/{interview_id}/evaluation", response_model=EvaluationOut)
async def get_evaluation(
    interview_id: str, user: CurrentUser = Depends(current_user), db: AsyncSession = Depends(get_db)
):
    return await EvaluationService(db, get_queue(), get_llm()).get_for_user(interview_id, user.id)


@router.get("/{interview_id}/learning-plan", response_model=LearningPlanOut)
async def get_learning_plan(
    interview_id: str, user: CurrentUser = Depends(current_user), db: AsyncSession = Depends(get_db)
):
    return await LearningService(db, get_llm()).get_for_user(interview_id, user.id)
