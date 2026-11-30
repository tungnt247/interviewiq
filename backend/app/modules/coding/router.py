from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.infra.state_store import get_state_store
from app.infra.storage import get_blob_store
from app.llm.factory import get_llm
from app.modules.coding.service import CodeSubmitIn, CodingService

router = APIRouter(tags=["live-coding"])


def _svc(db: AsyncSession = Depends(get_db)) -> CodingService:
    return CodingService(db, get_state_store(), get_queue(), get_llm(), get_blob_store())


@router.post("/interviews/{interview_id}/code")
async def submit_code(
    interview_id: str,
    body: CodeSubmitIn,
    user: CurrentUser = Depends(current_user),
    svc: CodingService = Depends(_svc),
):
    """Submit code (+ client-side test results) or a whiteboard; returns the AI code review
    and the interviewer's next utterances."""
    return await svc.submit(user.id, interview_id, body)


@router.get("/interviews/{interview_id}/code")
async def list_code(
    interview_id: str, user: CurrentUser = Depends(current_user), svc: CodingService = Depends(_svc)
):
    return [
        {
            "id": c.id,
            "question_id": c.question_id,
            "language": c.language,
            "code": c.code,
            "run_result": c.run_result,
            "review": c.review,
            "has_whiteboard": bool(c.whiteboard_key),
            "created_at": c.created_at.isoformat(),
        }
        for c in await svc.list_for(user.id, interview_id)
    ]
