from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.appearance.options import catalog
from app.appearance.schemas import (
    AppearancePatch,
    BackgroundImageOut,
    PresetIn,
    PresetOut,
    PresetPatch,
    ResolvedAppearance,
)
from app.appearance.service import AppearanceService
from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.infra.state_store import get_state_store
from app.infra.storage import get_blob_store
from app.llm.factory import get_llm
from app.modules.interviews.service import InterviewService

router = APIRouter(tags=["appearance"])


def _svc(db: AsyncSession = Depends(get_db)) -> AppearanceService:
    return AppearanceService(db, get_blob_store())


@router.get("/appearance/options")
async def options() -> dict:
    """Everything the appearance editor can offer, with vi/en labels."""
    return catalog()


# ------------------------------------------------------------------ presets
@router.get("/appearance/presets", response_model=list[PresetOut])
async def list_presets(
    target: Literal["interviewer", "candidate"] | None = None,
    user: CurrentUser = Depends(current_user),
    svc: AppearanceService = Depends(_svc),
):
    return await svc.list_presets(user.id, target)


@router.post("/appearance/presets", response_model=PresetOut, status_code=201)
async def create_preset(
    body: PresetIn,
    user: CurrentUser = Depends(current_user),
    svc: AppearanceService = Depends(_svc),
):
    return await svc.create_preset(user.id, body)


@router.patch("/appearance/presets/{preset_id}", response_model=PresetOut)
async def update_preset(
    preset_id: str,
    body: PresetPatch,
    user: CurrentUser = Depends(current_user),
    svc: AppearanceService = Depends(_svc),
):
    return await svc.update_preset(preset_id, user.id, body)


@router.delete("/appearance/presets/{preset_id}", status_code=204)
async def delete_preset(
    preset_id: str,
    user: CurrentUser = Depends(current_user),
    svc: AppearanceService = Depends(_svc),
) -> Response:
    await svc.delete_preset(preset_id, user.id)
    return Response(status_code=204)


# ------------------------------------------------------------------ virtual backgrounds
@router.post("/appearance/backgrounds", response_model=BackgroundImageOut, status_code=201)
async def upload_background(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(current_user),
    svc: AppearanceService = Depends(_svc),
):
    img = await svc.upload_background(user.id, await file.read())
    return svc.background_out(img)


@router.get("/appearance/backgrounds", response_model=list[BackgroundImageOut])
async def list_backgrounds(
    user: CurrentUser = Depends(current_user), svc: AppearanceService = Depends(_svc)
):
    return await svc.list_backgrounds(user.id)


@router.delete("/appearance/backgrounds/{image_id}", status_code=204)
async def delete_background(
    image_id: str, user: CurrentUser = Depends(current_user), svc: AppearanceService = Depends(_svc)
) -> Response:
    await svc.delete_background(image_id, user.id)
    return Response(status_code=204)


@router.get("/appearance/backgrounds/{image_id}/file")
async def background_file(
    image_id: str,
    exp: int = Query(...),
    sig: str = Query(...),
    svc: AppearanceService = Depends(_svc),
) -> Response:
    """Signed, unauthenticated (an <img>/WebGL texture can't send a bearer token)."""
    data = await svc.read_signed(image_id, exp, sig)
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


# ------------------------------------------------------------------ per interview
async def _interview(interview_id: str, user: CurrentUser, db: AsyncSession):
    return await InterviewService(db, get_state_store(), get_queue(), get_llm()).get(
        interview_id, user.id
    )


@router.get("/interviews/{interview_id}/appearance", response_model=ResolvedAppearance)
async def get_interview_appearance(
    interview_id: str, user: CurrentUser = Depends(current_user), db: AsyncSession = Depends(get_db)
):
    iv = await _interview(interview_id, user, db)
    return AppearanceService(db, get_blob_store()).view(iv)


@router.patch("/interviews/{interview_id}/appearance", response_model=ResolvedAppearance)
async def patch_interview_appearance(
    interview_id: str,
    body: AppearancePatch,
    user: CurrentUser = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    iv = await _interview(interview_id, user, db)
    return await AppearanceService(db, get_blob_store()).patch_interview(
        iv, body.interviewer, body.candidate
    )
