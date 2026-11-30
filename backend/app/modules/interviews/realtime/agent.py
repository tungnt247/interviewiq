"""LiveKit interviewer agent — the "AI person" in the video call.

Run:  python -m app.modules.interviews.realtime.agent start      (prod)
      python -m app.modules.interviews.realtime.agent dev        (hot reload)

Pipeline per room:  mic → VAD → streaming STT → InterviewService.answer() → TTS → speaker
The conversation brain is *our* InterviewEngine (same as text mode), not a free-running
LLM: we override `llm_node` so every turn goes through the service, is persisted, and
respects follow-up limits. Each agent worker process handles many rooms; LiveKit
dispatches rooms across worker replicas (scale on CPU / active jobs).

Written against livekit-agents 1.x — re-check names (`llm_node`, `AgentSession`,
`WorkerOptions`) against the version you pin.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterable

from livekit.agents import Agent, AgentSession, JobContext, WorkerOptions, cli, llm
from livekit.plugins import silero
from sqlalchemy import select

from app.core.logging import setup_logging
from app.db.base import SessionLocal
from app.db.models import Interview, InterviewTurn
from app.i18n.languages import get_language
from app.infra.queue import get_queue
from app.infra.state_store import get_state_store
from app.interviewers.personas import get_persona
from app.interviewers.styles import get_style
from app.llm.factory import get_llm
from app.modules.interviews.realtime.speech import build_stt, build_tts
from app.modules.interviews.service import InterviewService, interview_id_from_room

log = logging.getLogger(__name__)


async def announce_speaker(room, persona: str | None) -> None:
    """Panel interviews: tell the client which interviewer is talking (avatar highlight)."""
    if persona:
        payload = json.dumps({"type": "speaker", "persona": persona}).encode()
        await room.local_participant.publish_data(payload, reliable=True, topic="interview")


class InterviewerAgent(Agent):
    def __init__(self, interview_id: str, opening: list[tuple[str, str | None]], room) -> None:
        super().__init__(instructions="AI interviewer (conversation driven by InterviewEngine)")
        self._interview_id = interview_id
        self._opening = opening
        self._room = room
        self.finished = False

    async def on_enter(self) -> None:
        for text, speaker in self._opening:
            await announce_speaker(self._room, speaker)
            await self.session.say(text, allow_interruptions=False)

    async def llm_node(
        self, chat_ctx: llm.ChatContext, tools: list, model_settings
    ) -> AsyncIterable[str]:
        last_user = next(
            (i for i in reversed(chat_ctx.items) if getattr(i, "role", None) == "user"), None
        )
        text = (getattr(last_user, "text_content", "") or "").strip() if last_user else ""
        if not text or self.finished:
            return
        async with SessionLocal() as db:
            svc = InterviewService(db, get_state_store(), get_queue(), get_llm())
            out = await svc.answer(self._interview_id, text)
        for u in out.utterances:
            await announce_speaker(self._room, u.speaker)
            yield u.text + "\n"
        if out.done:
            self.finished = True


async def entrypoint(ctx: JobContext) -> None:
    interview_id = interview_id_from_room(ctx.room.name)
    if interview_id is None:
        log.warning("ignoring non-interview room %s", ctx.room.name)
        return
    await ctx.connect()

    async with SessionLocal() as db:
        iv = await db.get(Interview, interview_id)
        if iv is None or iv.status not in ("created", "live"):
            log.warning("interview not joinable", extra={"interview_id": interview_id})
            return
        lang = get_language(iv.language)
        persona, style = get_persona(iv.persona), get_style(iv.style)
        look = iv.interviewer_appearance or {}
        if look.get("renderer") == "provider_video":
            # Phase 2: start a photoreal avatar session from a vendor plugin here, built from
            # an approved stock character (never a user-supplied face). Until configured,
            # the browser renders the illustrated avatar from the same appearance snapshot.
            log.info(
                "provider_video avatar not configured; client renders illustrated",
                extra={"interview_id": interview_id},
            )
        svc = InterviewService(db, get_state_store(), get_queue(), get_llm())
        opening = [(u.text, u.speaker) for u in await svc.start(interview_id)]

    agent = InterviewerAgent(interview_id, opening, ctx.room)
    session = AgentSession(
        vad=silero.VAD.load(),
        stt=build_stt(lang),
        tts=build_tts(lang, persona.voice, style.tts_rate),
    )

    async def on_shutdown() -> None:
        # Candidate left / room closed: evaluate whatever was answered.
        async with SessionLocal() as db:
            await InterviewService(db, get_state_store(), get_queue(), get_llm()).complete(
                interview_id, abandoned_if_empty=True
            )

    ctx.add_shutdown_callback(on_shutdown)

    # The coding round advances the engine over HTTP (POST /interviews/{id}/code). The client
    # then sends a bare "speak" signal; the agent reads the interviewer's new turns from the
    # DB itself (it never speaks client-supplied text).
    async def speak_latest() -> None:
        async with SessionLocal() as db:
            turns = list(
                (
                    await db.execute(
                        select(InterviewTurn)
                        .where(InterviewTurn.interview_id == interview_id)
                        .order_by(InterviewTurn.seq.desc())
                        .limit(8)
                    )
                ).scalars()
            )
        pending = []
        for t in turns:  # newest first: collect interviewer turns after the last answer
            if t.role == "candidate":
                break
            pending.append(t)
        for t in reversed(pending):
            await announce_speaker(ctx.room, t.speaker)
            await session.say(t.content)

    def on_data(packet) -> None:
        if getattr(packet, "topic", None) != "interview":
            return
        try:
            msg = json.loads(bytes(packet.data).decode())
        except (ValueError, UnicodeDecodeError):
            return
        if msg.get("type") == "speak":
            asyncio.create_task(speak_latest())

    ctx.room.on("data_received", on_data)
    await session.start(room=ctx.room, agent=agent)


if __name__ == "__main__":
    setup_logging()
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
