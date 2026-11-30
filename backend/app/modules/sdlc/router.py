from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.sdlc.service import (
    AskIn,
    CreateIn,
    SdlcService,
    StageKey,
    SubmitIn,
    session_out,
)

router = APIRouter(prefix="/sdlc", tags=["sdlc-simulation"])


def _svc(db: AsyncSession = Depends(get_db)) -> SdlcService:
    return SdlcService(db, get_llm())


@router.post("", status_code=201)
async def create(
    body: CreateIn, user: CurrentUser = Depends(current_user), svc: SdlcService = Depends(_svc)
):
    return session_out(await svc.create(user.id, body))


@router.get("")
async def list_sessions(
    user: CurrentUser = Depends(current_user), svc: SdlcService = Depends(_svc)
):
    return [session_out(x) for x in await svc.list_for_user(user.id)]


@router.get("/{sid}")
async def get_session(
    sid: str, user: CurrentUser = Depends(current_user), svc: SdlcService = Depends(_svc)
):
    return session_out(await svc.get(user.id, sid))


@router.post("/{sid}/ask")
async def ask(
    sid: str,
    body: AskIn,
    user: CurrentUser = Depends(current_user),
    svc: SdlcService = Depends(_svc),
):
    return await svc.ask(user.id, sid, body)


@router.post("/{sid}/stages/{key}/submit")
async def submit(
    sid: str,
    key: StageKey,
    body: SubmitIn,
    user: CurrentUser = Depends(current_user),
    svc: SdlcService = Depends(_svc),
):
    return session_out(await svc.submit(user.id, sid, key, body))
