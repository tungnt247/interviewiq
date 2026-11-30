from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.stories.service import StoryIn, StoryPatch, StoryService, SuggestIn, story_out

router = APIRouter(prefix="/stories", tags=["story-bank"])


def _svc(db: AsyncSession = Depends(get_db)) -> StoryService:
    return StoryService(db, get_llm())


@router.get("")
async def list_stories(
    user: CurrentUser = Depends(current_user), svc: StoryService = Depends(_svc)
):
    return [story_out(s) for s in await svc.list_for_user(user.id)]


@router.post("", status_code=201)
async def create_story(
    body: StoryIn, user: CurrentUser = Depends(current_user), svc: StoryService = Depends(_svc)
):
    return story_out(await svc.create(user.id, body))


@router.patch("/{story_id}")
async def update_story(
    story_id: str,
    body: StoryPatch,
    user: CurrentUser = Depends(current_user),
    svc: StoryService = Depends(_svc),
):
    return story_out(await svc.update(user.id, story_id, body))


@router.delete("/{story_id}", status_code=204)
async def delete_story(
    story_id: str, user: CurrentUser = Depends(current_user), svc: StoryService = Depends(_svc)
) -> Response:
    await svc.delete(user.id, story_id)
    return Response(status_code=204)


@router.post("/suggest")
async def suggest(
    body: SuggestIn, user: CurrentUser = Depends(current_user), svc: StoryService = Depends(_svc)
):
    """Which of my stories fits this question best, and how to angle it."""
    return await svc.suggest(user.id, body)
