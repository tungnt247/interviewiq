from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.infra.state_store import get_state_store
from app.llm.factory import get_llm
from app.modules.interviews.schemas import InterviewOut
from app.modules.onsite.service import OnsiteIn, OnsiteService, StartRoundIn

router = APIRouter(prefix="/onsite", tags=["mock-onsite"])


def _svc(db: AsyncSession = Depends(get_db)) -> OnsiteService:
    return OnsiteService(db, get_state_store(), get_queue(), get_llm())


@router.post("", status_code=201)
async def create_onsite(
    body: OnsiteIn, user: CurrentUser = Depends(current_user), svc: OnsiteService = Depends(_svc)
):
    """Plan a realistic multi-round loop from the JD and prepare every round's questions."""
    return await svc.view(await svc.create(user.id, body))


@router.get("")
async def list_onsites(
    user: CurrentUser = Depends(current_user), svc: OnsiteService = Depends(_svc)
):
    return [await svc.view(x) for x in await svc.list_for_user(user.id)]


@router.get("/{loop_id}")
async def get_onsite(
    loop_id: str, user: CurrentUser = Depends(current_user), svc: OnsiteService = Depends(_svc)
):
    return await svc.view(await svc.get(user.id, loop_id))


@router.post("/{loop_id}/rounds/{n}/start", response_model=InterviewOut)
async def start_round(
    loop_id: str,
    n: int,
    body: StartRoundIn,
    user: CurrentUser = Depends(current_user),
    svc: OnsiteService = Depends(_svc),
):
    return await svc.start_round(user.id, loop_id, n, body)
