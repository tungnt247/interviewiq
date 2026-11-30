import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.infra.queue import get_queue
from app.infra.state_store import get_state_store
from app.llm.factory import get_llm
from app.modules.interviews.engine import Utterance
from app.modules.interviews.schemas import (
    CandidateMessage,
    CreateInterviewRequest,
    InterviewDetailOut,
    InterviewOut,
    RealtimeJoinOut,
    TurnOut,
)
from app.modules.interviews.service import InterviewService

router = APIRouter(prefix="/interviews", tags=["interviews"])


def _svc(db: AsyncSession = Depends(get_db)) -> InterviewService:
    return InterviewService(db, get_state_store(), get_queue(), get_llm())


@router.post("", response_model=InterviewOut, status_code=201)
async def create_interview(
    body: CreateInterviewRequest,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
):
    return await svc.create(user.id, body)


@router.get("", response_model=list[InterviewOut])
async def list_interviews(
    limit: int = Query(20, ge=1, le=100),
    before: str | None = Query(None, description="cursor: interview id"),
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
):
    """History for the Dashboard — scoped to the token's user (no user_id param)."""
    return await svc.list_for_user(user.id, limit, before)


@router.get("/{interview_id}", response_model=InterviewDetailOut)
async def get_interview(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
):
    iv = await svc.get(interview_id, user.id)
    turns = [TurnOut.model_validate(t) for t in await svc.turns(iv.id)]
    return InterviewDetailOut(**InterviewOut.model_validate(iv).model_dump(), turns=turns)


@router.delete("/{interview_id}", status_code=204)
async def delete_interview(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
) -> Response:
    await svc.delete(interview_id, user.id)
    return Response(status_code=204)


# ------------------------------------------------------------------ realtime (video/voice)
@router.post("/{interview_id}/realtime-token", response_model=RealtimeJoinOut)
async def realtime_token(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
):
    """Token for the browser to join the LiveKit room. The interviewer agent is dispatched
    to the room automatically and drives the conversation."""
    iv = await svc.get(interview_id, user.id)
    return svc.realtime_join(iv, user.id)


# ------------------------------------------------------------------ text mode (SSE)
def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream(utterances: list[Utterance], done: bool) -> AsyncIterator[str]:
    for u in utterances:
        # Word-chunked so the UI renders progressively, like the voice agent speaking.
        words = u.text.split(" ")
        for i in range(0, len(words), 6):
            yield _sse("delta", {"text": " ".join(words[i : i + 6]) + " "})
        yield _sse("turn", u.model_dump())
    yield _sse("done", {"interview_done": done})


@router.post("/{interview_id}/start")
async def start_text_interview(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
) -> StreamingResponse:
    await svc.get(interview_id, user.id)
    utterances = await svc.start(interview_id)
    return StreamingResponse(_stream(utterances, False), media_type="text/event-stream")


@router.post("/{interview_id}/messages")
async def send_message(
    interview_id: str,
    body: CandidateMessage,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
) -> StreamingResponse:
    await svc.get(interview_id, user.id)
    # Compute (and commit) before streaming: the DB session must not outlive the request.
    out = await svc.answer(interview_id, body.content, body.duration_ms)
    return StreamingResponse(_stream(out.utterances, out.done), media_type="text/event-stream")


@router.post("/{interview_id}/end", response_model=InterviewOut)
async def end_interview(
    interview_id: str,
    user: CurrentUser = Depends(current_user),
    svc: InterviewService = Depends(_svc),
):
    """Candidate ends early: evaluate what was answered (or mark abandoned)."""
    await svc.get(interview_id, user.id)
    await svc.complete(interview_id, abandoned_if_empty=True)
    return await svc.get(interview_id, user.id)
