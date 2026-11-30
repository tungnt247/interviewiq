import asyncio
import json
import logging
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.models import (
    CodeSubmission,
    Evaluation,
    Interview,
    InterviewTurn,
    Question,
    QuestionSet,
)
from app.domains.base import DomainPack
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.infra.queue import TaskQueue
from app.interviewers.personas import get_persona
from app.interviewers.styles import InterviewStyle, get_style
from app.llm.base import LLMClient
from app.modules.evaluation.metrics import aggregate, communication_metrics, count_units
from app.modules.evaluation.schemas import FeedbackSummary
from app.modules.evaluation.scoring import score_answer

log = logging.getLogger(__name__)

# Bounded fan-out per interview: N questions scored in parallel, without flooding the
# LLM provider's rate limit when many interviews finish at once.
_SCORING_CONCURRENCY = 4


def _score_system(
    pack: DomainPack, level: str, lang_name: str, style: InterviewStyle | None = None
) -> str:
    rubric = "\n".join(f"{k}: {v}" for k, v in sorted(pack.rubric.items()))
    language_focus = (
        " Also assess language quality (grammar, vocabulary, register/keigo, naturalness) "
        "and put specific corrections in language_notes."
        if pack.key == "comtor"
        else ""
    )
    return (
        f"You are a calibrated interview assessor for {pack.name}, evaluating a {level} "
        f"candidate. Score 1-5 strictly against the rubric relative to the level:\n{rubric}\n"
        "Base the score only on what the candidate actually said (the transcript may contain "
        "speech-to-text errors; don't penalise obvious transcription noise)."
        f"{language_focus} Write strengths, improvements and better_answer in {lang_name}."
        + (
            f" Interview style was '{style.name['en']}'. {style.evaluation_note}"
            if style and style.evaluation_note
            else ""
        )
        + " The rubric is the same for every interviewer and style, so scores stay comparable."
    )


class EvaluationService:
    def __init__(self, session: AsyncSession, queue: TaskQueue, llm: LLMClient) -> None:
        self._s = session
        self._queue = queue
        self._llm = llm

    async def get_for_user(self, interview_id: str, user_id: str) -> Evaluation:
        res = await self._s.execute(
            select(Evaluation)
            .join(Interview, Interview.id == Evaluation.interview_id)
            .where(Evaluation.interview_id == interview_id, Interview.user_id == user_id)
        )
        ev = res.scalar_one_or_none()
        if ev is None:
            raise NotFound("Evaluation not available yet")
        return ev

    # ---------------------------------------------------------------- worker side
    async def evaluate(self, interview_id: str) -> None:
        iv = await self._s.get(Interview, interview_id)
        if iv is None:
            return
        ev = (
            await self._s.execute(select(Evaluation).where(Evaluation.interview_id == interview_id))
        ).scalar_one_or_none()
        if ev is not None and ev.status == "done":
            return  # idempotent
        if ev is None:
            ev = Evaluation(interview_id=interview_id)
            self._s.add(ev)
        iv.status = "evaluating"
        await self._s.commit()

        try:
            pack = get_domain(iv.domain)
            lang = get_language(iv.language)
            qs = await self._s.get(QuestionSet, iv.question_set_id)
            level = qs.target_level or "junior"
            turns = list(
                (
                    await self._s.execute(
                        select(InterviewTurn)
                        .where(InterviewTurn.interview_id == interview_id)
                        .order_by(InterviewTurn.seq)
                    )
                ).scalars()
            )
            questions = {q.id: q for q in qs.questions}

            by_q: dict[str, list[InterviewTurn]] = defaultdict(list)
            for t in turns:
                if t.question_id:
                    by_q[t.question_id].append(t)
            answered = [
                (questions[qid], ts)
                for qid, ts in by_q.items()
                if qid in questions and any(t.role == "candidate" for t in ts)
            ]

            sem = asyncio.Semaphore(_SCORING_CONCURRENCY)
            style = get_style(iv.style)
            persona = get_persona(iv.persona)

            # Coding questions: the code review is part of the evidence.
            reviews = {
                c.question_id: c.review
                for c in (
                    await self._s.execute(
                        select(CodeSubmission).where(CodeSubmission.interview_id == interview_id)
                    )
                ).scalars()
            }

            async def score(q: Question, ts: list[InterviewTurn]) -> dict:
                exchange = [{"role": t.role, "text": t.content} for t in ts]
                review = reviews.get(q.id)
                async with sem:
                    res = await score_answer(
                        self._llm,
                        domain=iv.domain,
                        level=level,
                        language=iv.language,
                        question={
                            "text": q.text,
                            "type": q.type,
                            "competency": q.competency,
                            "difficulty": q.difficulty,
                            "expected_points": q.expected_points,
                            "extra": q.extra,
                        },
                        exchange=exchange,
                        style=style,
                        extra_context=f"Code review of the submitted solution: "
                        f"{json.dumps(review, ensure_ascii=False)}"
                        if review
                        else "",
                    )
                return {
                    "question_id": q.id,
                    "position": q.position,
                    "question": q.text,
                    "type": q.type,
                    "competency": q.competency,
                    "difficulty": q.difficulty,
                    "tokens": res.tokens,
                    **res.data.model_dump(),
                }

            scored = sorted(
                await asyncio.gather(*(score(q, ts) for q, ts in answered)),
                key=lambda s: s["position"],
            )
            comp_scores, overall = aggregate(pack, scored)

            cand = [(t.content, t.duration_ms) for t in turns if t.role == "candidate"]
            interviewer_units = sum(
                count_units(t.content, lang) for t in turns if t.role == "interviewer"
            )
            comm = communication_metrics(cand, interviewer_units, lang)
            # Future visual metrics (eye contact, posture) only make sense with a real camera.
            comm["video_mode"] = (iv.candidate_appearance or {}).get("video_mode", "camera")

            ranked = sorted(
                ((v["score"], k) for k, v in comp_scores.items() if v["score"] is not None)
            )
            summary = await self._llm.complete_json(
                task="evaluation.summary",
                system=_score_system(pack, level, lang.name, style)
                + f" Write the summary in the voice of the interviewer, {persona.display_name} "
                f"({persona.title('en')}), from their expertise: {persona.expertise}",
                prompt=(
                    "Write the overall feedback for the candidate.\n"
                    f"Overall: {overall}/100\nCompetency scores: "
                    f"{json.dumps(comp_scores, ensure_ascii=False)}\n"
                    f"Communication metrics: {json.dumps(comm)}\nPer-question notes: "
                    + json.dumps(
                        [
                            {k: s[k] for k in ("competency", "score", "strengths", "improvements")}
                            for s in scored
                        ],
                        ensure_ascii=False,
                    )
                ),
                schema=FeedbackSummary,
                tier="smart",
                context={
                    "overall_score": overall or 0,
                    "weak_competencies": [comp_scores[k]["name"] for s, k in ranked[:3] if s < 3.5],
                    "strong_competencies": [
                        comp_scores[k]["name"] for s, k in reversed(ranked) if s >= 3.5
                    ],
                },
            )

            ev.question_scores = scored
            ev.competency_scores = comp_scores
            ev.overall_score = overall
            ev.communication = comm
            ev.feedback = summary.data.model_dump()
            ev.model = summary.model
            ev.rubric_version = pack.version
            ev.status, ev.error = "done", None
            iv.overall_score = overall
            iv.tokens_used += sum(s["tokens"] for s in scored) + summary.tokens
            iv.status = "evaluated"
            await self._s.commit()
        except Exception as exc:
            log.exception("evaluation failed", extra={"interview_id": interview_id})
            await self._s.rollback()
            ev = (
                await self._s.execute(
                    select(Evaluation).where(Evaluation.interview_id == interview_id)
                )
            ).scalar_one()
            ev.status, ev.error = "failed", str(exc)[:500]
            (await self._s.get(Interview, interview_id)).status = "failed"
            await self._s.commit()
            return

        await self._queue.enqueue(
            "post_evaluation", job_id=f"post:{interview_id}", interview_id=interview_id
        )
