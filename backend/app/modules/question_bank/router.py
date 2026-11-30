from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.llm.factory import get_llm
from app.modules.question_bank.schemas import CreateQuestionSetRequest, QuestionSetOut
from app.modules.question_bank.service import QuestionBankService

router = APIRouter(prefix="/question-sets", tags=["question-bank"])


def _svc(db: AsyncSession = Depends(get_db)) -> QuestionBankService:
    return QuestionBankService(db, get_queue(), get_llm())


@router.post("", response_model=QuestionSetOut, status_code=202)
async def create_question_set(
    body: CreateQuestionSetRequest,
    user: CurrentUser = Depends(current_user),
    svc: QuestionBankService = Depends(_svc),
):
    """Generate a tailored question set from CV/JD. Async: poll until status=ready."""
    return await svc.create(user.id, body)


@router.get("", response_model=list[QuestionSetOut])
async def list_question_sets(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(current_user),
    svc: QuestionBankService = Depends(_svc),
):
    return await svc.list_for_user(user.id, limit, offset)


@router.get("/{qs_id}", response_model=QuestionSetOut)
async def get_question_set(
    qs_id: str, user: CurrentUser = Depends(current_user), svc: QuestionBankService = Depends(_svc)
):
    return await svc.get(qs_id, user.id)
