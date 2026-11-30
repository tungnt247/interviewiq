from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.interpretation.service import (
    AttemptIn,
    GlossaryIn,
    InterpretationService,
    SessionIn,
)

router = APIRouter(prefix="/interpretation", tags=["comtor-lab"])


def _svc(db: AsyncSession = Depends(get_db)) -> InterpretationService:
    return InterpretationService(db, get_llm())


def _g(g) -> dict:
    return {
        "id": g.id,
        "title": g.title,
        "source_language": g.source_language,
        "target_language": g.target_language,
        "jd_id": g.jd_id,
        "terms": g.terms,
        "created_at": g.created_at.isoformat(),
    }


def _sess(s) -> dict:
    return {
        "id": s.id,
        "source_language": s.source_language,
        "target_language": s.target_language,
        "level": s.level,
        "topic": s.topic,
        "glossary_id": s.glossary_id,
        "items": s.items,
        "created_at": s.created_at.isoformat(),
    }


@router.post("/glossaries", status_code=201)
async def create_glossary(
    body: GlossaryIn,
    user: CurrentUser = Depends(current_user),
    svc: InterpretationService = Depends(_svc),
):
    """IT glossary for the language pair, built from the JD (+ starter terms for ja→vi)."""
    return _g(await svc.create_glossary(user.id, body))


@router.get("/glossaries")
async def list_glossaries(
    user: CurrentUser = Depends(current_user), svc: InterpretationService = Depends(_svc)
):
    return [_g(g) for g in await svc.glossaries(user.id)]


@router.post("/sessions", status_code=201)
async def create_session(
    body: SessionIn,
    user: CurrentUser = Depends(current_user),
    svc: InterpretationService = Depends(_svc),
):
    return _sess(await svc.create_session(user.id, body))


@router.get("/sessions")
async def list_sessions(
    user: CurrentUser = Depends(current_user), svc: InterpretationService = Depends(_svc)
):
    return [_sess(s) for s in await svc.sessions(user.id)]


@router.get("/sessions/{sid}")
async def get_session(
    sid: str, user: CurrentUser = Depends(current_user), svc: InterpretationService = Depends(_svc)
):
    return _sess(await svc.get_session(user.id, sid))


@router.post("/sessions/{sid}/items/{idx}/attempts")
async def attempt(
    sid: str,
    idx: int,
    body: AttemptIn,
    user: CurrentUser = Depends(current_user),
    svc: InterpretationService = Depends(_svc),
):
    return await svc.attempt(user.id, sid, idx, body)


@router.get("/stats")
async def stats(
    user: CurrentUser = Depends(current_user), svc: InterpretationService = Depends(_svc)
):
    return await svc.stats(user.id)
