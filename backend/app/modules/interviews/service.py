import logging
import time

import jwt
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.appearance.service import AppearanceService
from app.core.config import Settings, get_settings
from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.base import utcnow
from app.db.models import Evaluation, Interview, InterviewTurn, LearningPlan, QuestionSet
from app.infra.queue import TaskQueue
from app.infra.state_store import StateStore
from app.infra.storage import get_blob_store
from app.interviewers.personas import get_persona
from app.interviewers.styles import get_style
from app.llm.base import LLMClient
from app.modules.interviews.engine import (
    EngineOutput,
    EngineState,
    InterviewEngine,
    QuestionSnapshot,
    Utterance,
)
from app.modules.interviews.schemas import CreateInterviewRequest, RealtimeJoinOut

log = logging.getLogger(__name__)

ROOM_PREFIX = "interview-"


def room_name_for(interview_id: str) -> str:
    return f"{ROOM_PREFIX}{interview_id}"


def interview_id_from_room(room: str) -> str | None:
    return room[len(ROOM_PREFIX) :] if room.startswith(ROOM_PREFIX) else None


def livekit_token(
    s: Settings, *, room: str, identity: str, name: str | None = None, can_publish: bool = True
) -> str:
    """LiveKit access token (standard JWT with a `video` grant) — no SDK needed."""
    now = int(time.time())
    claims = {
        "iss": s.livekit_api_key,
        "sub": identity,
        "name": name or identity,
        "nbf": now,
        "exp": now + s.livekit_token_ttl_s,
        "video": {
            "room": room,
            "roomJoin": True,
            "canPublish": can_publish,
            "canSubscribe": True,
            "canPublishData": True,
        },
    }
    return jwt.encode(claims, s.livekit_api_secret, algorithm="HS256")


class InterviewService:
    """Owns the interview lifecycle. Used by the HTTP API (text mode, history) and by the
    realtime agent worker (voice/video) — both go through the same methods."""

    def __init__(
        self,
        session: AsyncSession,
        state: StateStore,
        queue: TaskQueue,
        llm: LLMClient,
        settings: Settings | None = None,
    ) -> None:
        self._s = session
        self._state = state
        self._queue = queue
        self._settings = settings or get_settings()
        self._engine = InterviewEngine(llm, self._settings.max_follow_ups_per_question)

    # ------------------------------------------------------------------ CRUD
    async def create(self, user_id: str, req: CreateInterviewRequest) -> Interview:
        qs = (
            await self._s.execute(
                select(QuestionSet).where(
                    QuestionSet.id == req.question_set_id, QuestionSet.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if qs is None:
            raise NotFound("Question set not found")
        if qs.status != "ready" or not qs.questions:
            raise Conflict(f"Question set is not ready (status={qs.status})")
        persona = get_persona(req.persona or qs.persona)
        if not persona.supports(qs.domain, qs.language):
            raise Unprocessable(
                f"Interviewer '{persona.key}' does not run {qs.domain} interviews in {qs.language}"
            )
        style = get_style(req.style or qs.style)
        panel = None
        if req.panel:
            others = [k for k in dict.fromkeys(req.panel) if k != persona.key]
            for k in others:
                if not get_persona(k).supports(qs.domain, qs.language):
                    raise Unprocessable(
                        f"Interviewer '{k}' can't join a {qs.domain} panel in {qs.language}"
                    )
            panel = [persona.key, *others] if others else None
        look_iv, look_cand = await AppearanceService(self._s, get_blob_store()).resolve(
            user_id=user_id,
            persona=persona.key,
            style=style.key,
            interviewer=req.interviewer_appearance,
            interviewer_preset_id=req.interviewer_preset_id,
            candidate=req.candidate_appearance,
            candidate_preset_id=req.candidate_preset_id,
        )
        iv = Interview(
            user_id=user_id,
            question_set_id=qs.id,
            domain=qs.domain,
            language=qs.language,
            secondary_language=qs.secondary_language,
            mode=req.mode,
            persona=persona.key,
            style=style.key,
            interviewer_appearance=look_iv,
            panel=panel,
            candidate_appearance=look_cand,
        )
        self._s.add(iv)
        await self._s.flush()
        iv.room_name = room_name_for(iv.id)
        await self._s.commit()
        return iv

    async def get(self, interview_id: str, user_id: str) -> Interview:
        iv = (
            await self._s.execute(
                select(Interview)
                .where(Interview.id == interview_id, Interview.user_id == user_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if iv is None:
            raise NotFound("Interview not found")
        return iv

    async def list_for_user(self, user_id: str, limit: int, before: str | None) -> list[Interview]:
        """Keyset pagination on created_at (stable + index-only at any table size)."""
        q = select(Interview).where(Interview.user_id == user_id)
        if before:
            ref = await self.get(before, user_id)
            q = q.where(Interview.created_at < ref.created_at)
        q = q.order_by(Interview.created_at.desc()).limit(limit)
        return list((await self._s.execute(q)).scalars())

    async def turns(self, interview_id: str) -> list[InterviewTurn]:
        res = await self._s.execute(
            select(InterviewTurn)
            .where(InterviewTurn.interview_id == interview_id)
            .order_by(InterviewTurn.seq)
        )
        return list(res.scalars())

    async def delete(self, interview_id: str, user_id: str) -> None:
        iv = await self.get(interview_id, user_id)  # ownership check first
        await self._state.delete(iv.id)
        # Explicit child deletes (SQLite doesn't enforce ON DELETE CASCADE by default).
        for model in (InterviewTurn, Evaluation, LearningPlan):
            await self._s.execute(delete(model).where(model.interview_id == iv.id))
        await self._s.delete(iv)
        await self._s.commit()

    def realtime_join(self, iv: Interview, user_id: str) -> RealtimeJoinOut:
        if iv.status not in ("created", "live"):
            raise Conflict(f"Interview is {iv.status}")
        room = iv.room_name or room_name_for(iv.id)
        identity = f"user-{user_id}"
        return RealtimeJoinOut(
            url=self._settings.livekit_url,
            room=room,
            identity=identity,
            token=livekit_token(self._settings, room=room, identity=identity),
        )

    # ------------------------------------------------------------------ conversation
    async def start(self, interview_id: str) -> list[Utterance]:
        """Idempotent: safe to call from both the API and the agent when it joins."""
        async with self._state.lock(interview_id):
            st = await self._load_state(interview_id)
            out = self._engine.start(st)
            if out.utterances:
                iv = await self._s.get(Interview, interview_id)
                iv.status, iv.started_at = "live", utcnow()
                await self._persist_interviewer(st, out)
            await self._save_state(st)
            await self._s.commit()
            return out.utterances

    async def answer(
        self, interview_id: str, text: str, duration_ms: int | None = None
    ) -> EngineOutput:
        async with self._state.lock(interview_id):
            st = await self._load_state(interview_id)
            if st.phase == "intro":
                raise Conflict("Interview has not started")
            if st.phase == "done":
                return EngineOutput(utterances=[], done=True)
            q = st.current
            self._add_turn(
                st,
                role="candidate",
                content=text,
                question_id=q.id if q else None,
                is_follow_up=st.follow_ups_used > 0,
                duration_ms=duration_ms,
            )
            out = await self._engine.on_answer(st, text)
            await self._persist_interviewer(st, out)
            await self._save_state(st)
            await self._s.commit()  # durable after every turn
        if out.done:
            await self.complete(interview_id)
        return out

    async def complete(self, interview_id: str, *, abandoned_if_empty: bool = False) -> None:
        iv = await self._s.get(Interview, interview_id)
        if iv is None or iv.status in ("completed", "evaluating", "evaluated", "abandoned"):
            return
        st = await self._state.get(interview_id)
        answered = await self._s.scalar(
            select(func.count())
            .select_from(InterviewTurn)
            .where(InterviewTurn.interview_id == interview_id, InterviewTurn.role == "candidate")
        )
        iv.ended_at = utcnow()
        iv.tokens_used = (st or {}).get("tokens", iv.tokens_used)
        if abandoned_if_empty and not answered:
            iv.status = "abandoned"
            await self._s.commit()
            await self._state.delete(interview_id)
            return
        iv.status = "completed"
        await self._s.commit()
        await self._state.delete(interview_id)
        await self._queue.enqueue(
            "evaluate_interview", job_id=f"eval:{interview_id}", interview_id=interview_id
        )

    # ------------------------------------------------------------------ state helpers
    async def _load_state(self, interview_id: str) -> EngineState:
        raw = await self._state.get(interview_id)
        if raw is not None:
            return EngineState.model_validate(raw)
        iv = await self._s.get(Interview, interview_id)
        if iv is None:
            raise NotFound("Interview not found")
        if iv.status not in ("created", "live"):
            raise Conflict(f"Interview is {iv.status}")
        qs = await self._s.get(QuestionSet, iv.question_set_id)
        st = EngineState(
            interview_id=iv.id,
            domain=iv.domain,
            language=iv.language,
            secondary_language=iv.secondary_language,
            persona=iv.persona,
            style=iv.style,
            panel=iv.panel or [],
            questions=[
                QuestionSnapshot(
                    id=q.id,
                    type=q.type,
                    competency=q.competency,
                    text=q.text,
                    expected_points=q.expected_points,
                    follow_ups=q.follow_ups,
                    extra=q.extra,
                )
                for q in qs.questions
            ],
        )
        if iv.status == "live":
            # State expired / lost (e.g. Redis flush): rebuild position from the transcript.
            await self._rehydrate(st)
        return st

    async def _rehydrate(self, st: EngineState) -> None:
        turns = await self.turns(st.interview_id)
        st.phase = "questioning"
        st.seq = (turns[-1].seq + 1) if turns else 0
        asked = [t.question_id for t in turns if t.role == "interviewer" and t.question_id]
        if asked:
            ids = [q.id for q in st.questions]
            st.index = ids.index(asked[-1]) if asked[-1] in ids else 0

    async def _save_state(self, st: EngineState) -> None:
        await self._state.set(
            st.interview_id, st.model_dump(), ttl_s=self._settings.interview_state_ttl_s
        )

    def _add_turn(
        self,
        st: EngineState,
        *,
        role: str,
        content: str,
        question_id: str | None,
        is_follow_up: bool = False,
        duration_ms: int | None = None,
        speaker: str | None = None,
    ) -> None:
        self._s.add(
            InterviewTurn(
                interview_id=st.interview_id,
                seq=st.seq,
                role=role,
                question_id=question_id,
                is_follow_up=is_follow_up,
                content=content,
                language=st.language,
                duration_ms=duration_ms,
                speaker=speaker,
                created_at=utcnow(),
            )
        )
        st.seq += 1

    async def _persist_interviewer(self, st: EngineState, out: EngineOutput) -> None:
        for u in out.utterances:
            self._add_turn(
                st,
                role="interviewer",
                content=u.text,
                speaker=u.speaker,
                question_id=u.question_id,
                is_follow_up=u.is_follow_up,
            )
        await self._s.flush()
