from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.selfintro.service import AttemptIn, SelfIntroIn, SelfIntroService

router = APIRouter(prefix="/self-intro", tags=["self-intro"])


def _svc(db: AsyncSession = Depends(get_db)) -> SelfIntroService:
    return SelfIntroService(db, get_llm())


def _out(x) -> dict:
    return {
        "id": x.id,
        "language": x.language,
        "duration_s": x.duration_s,
        "register": x.register,
        "script": x.script,
        "attempts": x.attempts,
        "created_at": x.created_at.isoformat(),
    }


@router.post("", status_code=201)
async def create(
    body: SelfIntroIn,
    user: CurrentUser = Depends(current_user),
    svc: SelfIntroService = Depends(_svc),
):
    return _out(await svc.create(user.id, body))


@router.get("")
async def list_intros(
    user: CurrentUser = Depends(current_user), svc: SelfIntroService = Depends(_svc)
):
    return [_out(x) for x in await svc.list_for(user.id)]


@router.get("/{intro_id}")
async def get_intro(
    intro_id: str, user: CurrentUser = Depends(current_user), svc: SelfIntroService = Depends(_svc)
):
    return _out(await svc.get(user.id, intro_id))


@router.post("/{intro_id}/attempts")
async def attempt(
    intro_id: str,
    body: AttemptIn,
    user: CurrentUser = Depends(current_user),
    svc: SelfIntroService = Depends(_svc),
):
    return await svc.attempt(user.id, intro_id, body)
