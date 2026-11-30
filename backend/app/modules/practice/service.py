"""Retake one question · mastery tracking · spaced repetition · daily drill."""

from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.base import utcnow
from app.db.models import Drill, Interview, QuestionRetake, QuestionSet, ReviewItem, SkillState
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.interviewers.styles import get_style
from app.llm.base import LLMClient
from app.modules.common import evaluation_for, latest_context, owned_interview
from app.modules.evaluation.scoring import score_answer
from app.modules.practice.logic import Card, Mastery, next_due, observe, sm2, streak
from app.modules.question_bank.schemas import GeneratedQuestionSet

DRILL_SIZE = 5
MAX_REVIEWS_PER_DRILL = 3


class RetakeIn(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=8000)


class DrillIn(BaseModel):
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="User's local date")
    domain: str | None = None
    language: str | None = None


class PracticeService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    # ------------------------------------------------------------------ mastery
    async def observe(
        self, user_id: str, domain: str, competency: str, score: int, difficulty: int
    ) -> SkillState:
        st = (
            await self._s.execute(
                select(SkillState).where(
                    SkillState.user_id == user_id,
                    SkillState.domain == domain,
                    SkillState.competency == competency,
                )
            )
        ).scalar_one_or_none()
        if st is None:
            st = SkillState(
                user_id=user_id,
                domain=domain,
                competency=competency,
                mastery=2.5,
                uncertainty=1.5,
                observations=0,
                history=[],
                updated_at=utcnow(),
            )
            self._s.add(st)
        m = observe(Mastery(st.mastery, st.uncertainty, st.observations), score, difficulty)
        st.mastery, st.uncertainty, st.observations = m.mean, m.std, m.n
        st.history = [*(st.history or []), m.mean][-20:]
        st.updated_at = utcnow()
        await self._s.flush()
        return st

    async def skills(self, user_id: str, domain: str | None, today: str | None) -> dict:
        domain = domain or (await latest_context(self._s, user_id))[0]
        pack = get_domain(domain)
        rows = {
            r.competency: r
            for r in (
                await self._s.execute(
                    select(SkillState).where(
                        SkillState.user_id == user_id, SkillState.domain == domain
                    )
                )
            ).scalars()
        }
        done_days = {
            d
            for (d,) in (
                await self._s.execute(
                    select(Drill.day).where(Drill.user_id == user_id, Drill.status == "done")
                )
            ).all()
        }
        due = len(
            (
                await self._s.execute(
                    select(ReviewItem.id).where(
                        ReviewItem.user_id == user_id, ReviewItem.due_at <= utcnow()
                    )
                )
            ).all()
        )
        items = []
        for c in pack.competencies:
            r = rows.get(c.key)
            hist = (r.history if r else []) or []
            items.append(
                {
                    "competency": c.key,
                    "name": c.name,
                    "mastery": round(r.mastery, 2) if r else None,
                    "uncertainty": round(r.uncertainty, 2) if r else None,
                    "observations": r.observations if r else 0,
                    "trend": round(hist[-1] - hist[-5], 2) if len(hist) >= 5 else None,
                    "history": hist[-10:],
                }
            )
        return {
            "domain": domain,
            "skills": items,
            "reviews_due": due,
            "streak": streak(done_days, today or datetime.now(UTC).date().isoformat()),
        }

    # ------------------------------------------------------------------ reviews (SM-2)
    async def add_review(
        self,
        *,
        user_id: str,
        domain: str,
        language: str,
        competency: str,
        question: dict,
        source_id: str,
        score: int,
    ) -> None:
        exists = (
            await self._s.execute(
                select(ReviewItem).where(
                    ReviewItem.user_id == user_id, ReviewItem.source_question_id == source_id
                )
            )
        ).scalar_one_or_none()
        if exists:
            return
        card = sm2(Card(), score)
        self._s.add(
            ReviewItem(
                user_id=user_id,
                domain=domain,
                language=language,
                competency=competency,
                question=question,
                source_question_id=source_id,
                ease=card.ease,
                interval_days=card.interval_days,
                repetitions=card.repetitions,
                due_at=next_due(utcnow(), card),
                last_score=score,
            )
        )
        await self._s.flush()

    async def review_answered(self, item: ReviewItem, score: int) -> None:
        card = sm2(Card(item.ease, item.interval_days, item.repetitions), score)
        item.ease, item.interval_days, item.repetitions = (
            card.ease,
            card.interval_days,
            card.repetitions,
        )
        item.due_at = next_due(utcnow(), card)
        item.last_score = score

    async def ingest_evaluation(
        self, iv: Interview, question_scores: list[dict], questions: dict
    ) -> None:
        """Post-evaluation: feed every scored answer into mastery + review queue."""
        for qs in question_scores:
            await self.observe(
                iv.user_id, iv.domain, qs["competency"], qs["score"], qs.get("difficulty", 3)
            )
            if qs["score"] <= 2 and qs["question_id"] in questions:
                q = questions[qs["question_id"]]
                await self.add_review(
                    user_id=iv.user_id,
                    domain=iv.domain,
                    language=iv.language,
                    competency=q.competency,
                    score=qs["score"],
                    source_id=q.id,
                    question={
                        "text": q.text,
                        "type": q.type,
                        "competency": q.competency,
                        "difficulty": q.difficulty,
                        "expected_points": q.expected_points,
                        "extra": q.extra,
                    },
                )

    # ------------------------------------------------------------------ retake
    async def retake(
        self, user_id: str, interview_id: str, question_id: str, body: RetakeIn
    ) -> QuestionRetake:
        iv = await owned_interview(self._s, interview_id, user_id)
        ev = await evaluation_for(self._s, interview_id)
        qs = await self._s.get(QuestionSet, iv.question_set_id)
        q = next((x for x in qs.questions if x.id == question_id), None)
        if q is None:
            raise NotFound("Question not found in this interview")
        prev = next((x for x in ev.question_scores if x["question_id"] == question_id), None)
        question = {
            "text": q.text,
            "type": q.type,
            "competency": q.competency,
            "difficulty": q.difficulty,
            "expected_points": q.expected_points,
            "extra": q.extra,
        }
        res = await score_answer(
            self._llm,
            domain=iv.domain,
            level=qs.target_level or "junior",
            language=iv.language,
            question=question,
            style=get_style(iv.style),
            exchange=[
                {"role": "interviewer", "text": q.text},
                {"role": "candidate", "text": body.answer},
            ],
        )
        new = res.data.model_dump()
        prev_improvements = set((prev or {}).get("improvements", []))
        result = {
            "previous": prev,
            "current": new,
            "delta": new["score"] - (prev or {}).get("score", new["score"]),
            "resolved": sorted(prev_improvements - set(new["improvements"])),
        }
        rt = QuestionRetake(
            user_id=user_id,
            interview_id=iv.id,
            question_id=q.id,
            answer=body.answer,
            previous_score=(prev or {}).get("score"),
            score=new["score"],
            result=result,
        )
        self._s.add(rt)
        await self.observe(user_id, iv.domain, q.competency, new["score"], q.difficulty)
        item = (
            await self._s.execute(
                select(ReviewItem).where(
                    ReviewItem.user_id == user_id, ReviewItem.source_question_id == q.id
                )
            )
        ).scalar_one_or_none()
        if item:
            await self.review_answered(item, new["score"])
        await self._s.commit()
        return rt

    async def retakes(self, user_id: str, interview_id: str) -> list[QuestionRetake]:
        await owned_interview(self._s, interview_id, user_id)
        return list(
            (
                await self._s.execute(
                    select(QuestionRetake)
                    .where(QuestionRetake.interview_id == interview_id)
                    .order_by(QuestionRetake.created_at)
                )
            ).scalars()
        )

    # ------------------------------------------------------------------ daily drill
    async def today(self, user_id: str, body: DrillIn) -> Drill:
        existing = (
            await self._s.execute(
                select(Drill).where(Drill.user_id == user_id, Drill.day == body.day)
            )
        ).scalar_one_or_none()
        if existing:
            return existing
        d_domain, d_lang, level = await latest_context(self._s, user_id)
        domain, language = body.domain or d_domain, body.language or d_lang
        pack = get_domain(domain)
        get_language(language)

        end_of_day = datetime.strptime(body.day, "%Y-%m-%d").replace(tzinfo=UTC) + timedelta(days=1)
        due = list(
            (
                await self._s.execute(
                    select(ReviewItem)
                    .where(
                        ReviewItem.user_id == user_id,
                        ReviewItem.domain == domain,
                        ReviewItem.due_at < end_of_day,
                    )
                    .order_by(ReviewItem.due_at)
                    .limit(MAX_REVIEWS_PER_DRILL)
                )
            ).scalars()
        )
        items: list[dict] = [
            {"kind": "review", "review_item_id": r.id, "question": r.question} for r in due
        ]

        # Weakest competency (lowest mastery; unassessed ones count as weak).
        states = {
            s.competency: s.mastery
            for s in (
                await self._s.execute(
                    select(SkillState).where(
                        SkillState.user_id == user_id, SkillState.domain == domain
                    )
                )
            ).scalars()
        }
        weakest = min(pack.competency_keys, key=lambda k: states.get(k, 2.4))
        new_count = max(2, DRILL_SIZE - len(items))
        gen = await self._llm.complete_json(
            task="drills.generate",
            system=f"You write short practice interview questions for {pack.name} in "
            f"{get_language(language).name}. Each answerable in about 1-2 minutes.",
            prompt=f"Write {new_count} questions for a {level} candidate on competency "
            f"'{weakest}' ({pack.competency(weakest).description}). Use question type "
            f"keys from: {', '.join(pack.question_type_keys)}.",
            schema=GeneratedQuestionSet,
            tier="fast",
            context={
                "count": new_count,
                "question_types": pack.question_type_keys[:2],
                "competencies": [weakest],
                "language": language,
            },
        )
        for q in gen.data.questions[:new_count]:
            if q.competency not in pack.competency_keys:
                q.competency = weakest
            items.append({"kind": "new", "question": q.model_dump()})
        drill = Drill(user_id=user_id, day=body.day, domain=domain, language=language, items=items)
        self._s.add(drill)
        await self._s.commit()
        return drill

    async def get_drill(self, user_id: str, drill_id: str) -> Drill:
        d = (
            await self._s.execute(
                select(Drill).where(Drill.id == drill_id, Drill.user_id == user_id)
            )
        ).scalar_one_or_none()
        if d is None:
            raise NotFound("Drill not found")
        return d

    async def answer(self, user_id: str, drill_id: str, idx: int, body: AnswerIn) -> Drill:
        d = await self.get_drill(user_id, drill_id)
        if not 0 <= idx < len(d.items):
            raise Unprocessable("No such drill item")
        item = dict(d.items[idx])
        if item.get("score") is not None:
            raise Conflict("Already answered")
        q = item["question"]
        _, _, level = await latest_context(self._s, user_id)
        res = await score_answer(
            self._llm,
            domain=d.domain,
            level=level,
            language=d.language,
            question=q,
            exchange=[
                {"role": "interviewer", "text": q["text"]},
                {"role": "candidate", "text": body.answer},
            ],
        )
        sc = res.data.model_dump()
        item.update(answer=body.answer, score=sc["score"], feedback=sc)
        await self.observe(user_id, d.domain, q["competency"], sc["score"], q.get("difficulty", 3))
        if item["kind"] == "review":
            r = await self._s.get(ReviewItem, item["review_item_id"])
            if r:
                await self.review_answered(r, sc["score"])
        elif sc["score"] <= 2:
            await self.add_review(
                user_id=user_id,
                domain=d.domain,
                language=d.language,
                competency=q["competency"],
                question=q,
                score=sc["score"],
                source_id=f"drill:{d.id}:{idx}",
            )
        items = list(d.items)
        items[idx] = item
        d.items = items
        if all(i.get("score") is not None for i in items):
            d.status = "done"
        await self._s.commit()
        return d
