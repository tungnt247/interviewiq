"""Mock Onsite: the JD → a realistic multi-round loop (HR → tech → client…), each round a
normal interview with its own expert/style, then a hiring-committee style report."""

from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.models import Interview, OnsiteLoop, QuestionSet
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.infra.queue import TaskQueue
from app.infra.state_store import StateStore
from app.interviewers.personas import get_persona, personas_for, recommend_persona
from app.interviewers.styles import STYLES
from app.llm.base import LLMClient
from app.modules.common import owned_document
from app.modules.interviews.schemas import CreateInterviewRequest, Mode
from app.modules.interviews.service import InterviewService
from app.modules.question_bank.schemas import CreateQuestionSetRequest
from app.modules.question_bank.service import QuestionBankService

MAX_ROUNDS = 4


class BlueprintRound(BaseModel):
    name: str
    persona: str
    style: str
    focus: str
    question_count: int = Field(5, ge=3, le=12)


class Blueprint(BaseModel):
    company_type: str
    summary: str
    rounds: list[BlueprintRound] = Field(min_length=1, max_length=MAX_ROUNDS)


class OnsiteReport(BaseModel):
    decision: Literal["strong_hire", "hire", "lean_hire", "lean_no", "no"]
    summary: str
    strengths: list[str] = []
    risks: list[str] = []
    per_round: list[str] = []


class OnsiteIn(BaseModel):
    cv_id: str | None = None
    jd_id: str | None = None
    domain: str = "it"
    language: str = "vi"
    secondary_language: str | None = None
    target_level: str | None = None
    max_rounds: int = Field(3, ge=1, le=MAX_ROUNDS)


class StartRoundIn(BaseModel):
    mode: Mode = "video"


class OnsiteService:
    def __init__(
        self, session: AsyncSession, state: StateStore, queue: TaskQueue, llm: LLMClient
    ) -> None:
        self._s = session
        self._state = state
        self._queue = queue
        self._llm = llm

    async def create(self, user_id: str, body: OnsiteIn) -> OnsiteLoop:
        if not (body.cv_id or body.jd_id):
            raise Unprocessable("Provide at least one of cv_id / jd_id")
        pack = get_domain(body.domain)
        get_language(body.language)
        jd = (
            (await owned_document(self._s, body.jd_id, user_id, "jd")).profile if body.jd_id else {}
        )
        if body.cv_id:
            await owned_document(self._s, body.cv_id, user_id, "cv")
        experts = personas_for(pack.key, body.language)
        res = await self._llm.complete_json(
            task="onsite.blueprint",
            system=(
                "You design realistic interview loops. Given the job, choose the rounds a "
                "real company would run (typically HR screen → technical → hiring manager "
                "or client), each with one interviewer and one style from the lists. "
                f"Max {body.max_rounds} rounds."
            ),
            prompt=(
                f"Job: {jd}\nInterviewers: "
                + "; ".join(f"{p.key} = {p.title('en')} ({p.expertise})" for p in experts)
                + f"\nStyles: {', '.join(STYLES)}"
            ),
            schema=Blueprint,
            tier="smart",
            context={"experts": [p.key for p in experts], "max_rounds": body.max_rounds},
        )
        level = body.target_level or (jd or {}).get("seniority")
        rounds = []
        for i, r in enumerate(res.data.rounds[: body.max_rounds]):
            persona = (
                r.persona
                if r.persona in {p.key for p in experts}
                else recommend_persona(pack.key, body.language, jd.get("title"), level).key
            )
            style = r.style if r.style in STYLES else get_persona(persona).default_style
            rounds.append(
                {
                    "index": i,
                    "name": r.name,
                    "persona": persona,
                    "style": style,
                    "focus": r.focus,
                    "question_count": r.question_count,
                }
            )
        loop = OnsiteLoop(
            user_id=user_id,
            cv_id=body.cv_id,
            jd_id=body.jd_id,
            domain=pack.key,
            language=body.language,
            secondary_language=body.secondary_language,
            blueprint={"company_type": res.data.company_type, "summary": res.data.summary},
            rounds=[],
            status="planning",
        )
        self._s.add(loop)
        await self._s.commit()

        qb = QuestionBankService(self._s, self._queue, self._llm)
        for r in rounds:
            qs = await qb.create(
                user_id,
                CreateQuestionSetRequest(
                    cv_id=body.cv_id,
                    jd_id=body.jd_id,
                    domain=pack.key,
                    language=body.language,
                    secondary_language=body.secondary_language,
                    target_level=level if level in pack.levels else None,
                    question_count=r["question_count"],
                    persona=r["persona"],
                    style=r["style"],
                ),
            )
            r.update(question_set_id=qs.id, interview_id=None, status="pending", score=None)
        loop = await self._s.get(OnsiteLoop, loop.id)
        loop.rounds = rounds
        loop.status = "ready"
        await self._s.commit()
        return loop

    async def get(self, user_id: str, loop_id: str) -> OnsiteLoop:
        loop = (
            await self._s.execute(
                select(OnsiteLoop)
                .where(OnsiteLoop.id == loop_id, OnsiteLoop.user_id == user_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if loop is None:
            raise NotFound("Onsite not found")
        return loop

    async def view(self, loop: OnsiteLoop) -> dict:
        ids = [r["question_set_id"] for r in loop.rounds]
        qs_status = (
            {
                q.id: q.status
                for q in (
                    await self._s.execute(select(QuestionSet).where(QuestionSet.id.in_(ids)))
                ).scalars()
            }
            if ids
            else {}
        )
        rounds = [
            {
                **r,
                "persona_name": get_persona(r["persona"]).display_name,
                "persona_title": get_persona(r["persona"]).title(loop.language),
                "question_set_status": qs_status.get(r["question_set_id"]),
            }
            for r in loop.rounds
        ]
        return {
            "id": loop.id,
            "domain": loop.domain,
            "language": loop.language,
            "status": loop.status,
            "blueprint": loop.blueprint,
            "rounds": rounds,
            "report": loop.report,
            "error": loop.error,
            "created_at": loop.created_at.isoformat(),
        }

    async def list_for_user(self, user_id: str) -> list[OnsiteLoop]:
        return list(
            (
                await self._s.execute(
                    select(OnsiteLoop)
                    .where(OnsiteLoop.user_id == user_id)
                    .order_by(OnsiteLoop.created_at.desc())
                )
            ).scalars()
        )

    async def start_round(
        self, user_id: str, loop_id: str, n: int, body: StartRoundIn
    ) -> Interview:
        loop = await self.get(user_id, loop_id)
        if not 0 <= n < len(loop.rounds):
            raise NotFound("Round not found")
        rounds = [dict(r) for r in loop.rounds]
        if any(r["status"] != "done" for r in rounds[:n]):
            raise Conflict("Finish the previous rounds first — onsites run in order")
        r = rounds[n]
        if r["interview_id"]:
            raise Conflict("Round already started")
        iv = await InterviewService(self._s, self._state, self._queue, self._llm).create(
            user_id,
            CreateInterviewRequest(
                question_set_id=r["question_set_id"],
                mode=body.mode,
                persona=r["persona"],
                style=r["style"],
            ),
        )
        iv = await self._s.get(Interview, iv.id)
        iv.onsite_id, iv.onsite_round = loop.id, n
        r.update(interview_id=iv.id, status="in_progress")
        rounds[n] = r
        loop.rounds = rounds
        loop.status = "in_progress"
        await self._s.commit()
        return iv

    async def on_interview_evaluated(self, iv: Interview) -> None:
        """Post-evaluation hook: mark the round done; when all are, write the report."""
        if not iv.onsite_id:
            return
        loop = await self._s.get(OnsiteLoop, iv.onsite_id)
        rounds = [dict(r) for r in loop.rounds]
        for r in rounds:
            if r["interview_id"] == iv.id:
                r.update(status="done", score=iv.overall_score)
        loop.rounds = rounds
        if all(r["status"] == "done" for r in rounds):
            loop.status = "reporting"
            await self._s.flush()
            await self._report(loop)
        await self._s.flush()

    async def _report(self, loop: OnsiteLoop) -> None:
        from app.db.models import Evaluation

        evs = {
            e.interview_id: e
            for e in (
                await self._s.execute(
                    select(Evaluation).where(
                        Evaluation.interview_id.in_([r["interview_id"] for r in loop.rounds])
                    )
                )
            ).scalars()
        }
        summary = [
            {
                "round": r["name"],
                "interviewer": r["persona"],
                "score": r["score"],
                "feedback": (
                    evs.get(r["interview_id"]).feedback if evs.get(r["interview_id"]) else {}
                ),
            }
            for r in loop.rounds
        ]
        scores = [r["score"] for r in loop.rounds if r["score"] is not None]
        overall = round(sum(scores) / len(scores)) if scores else None
        res = await self._llm.complete_json(
            task="onsite.report",
            system=(
                "You are the hiring committee. Combine the round results into a decision "
                "with honest reasoning. A single weak round on a must-have skill can block "
                f"an offer. Write in {get_language(loop.language).name}."
            ),
            prompt=str(summary),
            schema=OnsiteReport,
            tier="smart",
            context={"overall": overall or 0, "rounds": summary},
        )
        loop.report = {"overall_score": overall, **res.data.model_dump()}
        loop.status = "done"
