"""Roadmap tutor: verify a study task with a short quiz before it counts as done, and a
Socratic Q&A helper for the task's topics."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.base import utcnow
from app.db.models import LearningPlan, TaskCheck
from app.i18n.languages import get_language
from app.llm.base import ChatMessage, LLMClient, untrusted
from app.modules.common import owned_interview

PASS_MARK = 0.7


class QuizQuestion(BaseModel):
    id: str
    kind: Literal["mcq", "short"]
    prompt: str
    options: list[str] = []
    answer_index: int | None = None  # mcq only (never sent to the client)
    rubric: str = ""  # short only: what a correct answer must contain

    @model_validator(mode="after")
    def _valid(self) -> "QuizQuestion":
        if self.kind == "mcq" and (
            len(self.options) < 2
            or self.answer_index is None
            or not 0 <= self.answer_index < len(self.options)
        ):
            raise ValueError("mcq needs ≥2 options and a valid answer_index")
        return self


class Quiz(BaseModel):
    questions: list[QuizQuestion] = Field(min_length=2, max_length=6)


class ShortGrade(BaseModel):
    correct: bool
    feedback: str


class SubmitIn(BaseModel):
    answers: list[str | int]


class AskIn(BaseModel):
    interview_id: str
    task_key: str
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict] = Field(default_factory=list, max_length=20)


def public_quiz(quiz: list[dict]) -> list[dict]:
    """Strip answers/rubrics before sending to the browser."""
    return [{k: v for k, v in q.items() if k not in ("answer_index", "rubric")} for q in quiz]


class TutorService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    async def _plan_task(
        self, user_id: str, interview_id: str, task_key: str
    ) -> tuple[LearningPlan, dict, str]:
        iv = await owned_interview(self._s, interview_id, user_id)
        plan = (
            await self._s.execute(select(LearningPlan).where(LearningPlan.interview_id == iv.id))
        ).scalar_one_or_none()
        if plan is None or plan.status != "done":
            raise Conflict("Learning plan not ready")
        try:
            w, i = (int(x) for x in task_key.split(":"))
            week = next(x for x in plan.plan["weeks"] if x["week"] == w)
            task = week["tasks"][i]
        except (ValueError, StopIteration, IndexError) as exc:
            raise NotFound("Task not found") from exc
        return plan, task, iv.language

    async def create_quiz(self, user_id: str, interview_id: str, task_key: str) -> TaskCheck:
        plan, task, language = await self._plan_task(user_id, interview_id, task_key)
        topics = [t for r in task.get("resources", []) for t in r.get("topics", [])]
        res = await self._llm.complete_json(
            task="tutor.quiz",
            system=(
                f"You are a strict but friendly tutor. Write a short quiz (3-4 questions, "
                f"mostly multiple choice, at most one short-answer) that checks real "
                f"understanding — not trivia — of the task's topics. Write in "
                f"{get_language(language).name}. For short answers give a rubric."
            ),
            prompt=f"Task: {task['title']}\nTopics: {', '.join(topics) or task['title']}\n"
            f"Practice: {task.get('practice', '')}",
            schema=Quiz,
            tier="fast",
            context={"topics": topics or [task["title"]]},
        )
        check = TaskCheck(
            user_id=user_id,
            interview_id=interview_id,
            task_key=task_key,
            quiz=[q.model_dump() for q in res.data.questions],
        )
        self._s.add(check)
        await self._s.commit()
        return check

    async def submit(self, user_id: str, check_id: str, body: SubmitIn) -> TaskCheck:
        check = (
            await self._s.execute(
                select(TaskCheck).where(TaskCheck.id == check_id, TaskCheck.user_id == user_id)
            )
        ).scalar_one_or_none()
        if check is None:
            raise NotFound("Quiz not found")
        if check.status != "pending":
            raise Conflict("Quiz already submitted — start a new one to retry")
        if len(body.answers) != len(check.quiz):
            raise Unprocessable("Answer every question")
        grading, correct = [], 0
        for q, a in zip(check.quiz, body.answers, strict=True):
            if q["kind"] == "mcq":
                ok = isinstance(a, int) and a == q["answer_index"]
                grading.append({"id": q["id"], "correct": ok, "answer_index": q["answer_index"]})
            else:
                g = await self._llm.complete_json(
                    task="tutor.grade_short",
                    system="Grade the answer against the rubric. Be fair to paraphrases.",
                    prompt=f"Question: {q['prompt']}\nRubric: {q['rubric']}\n"
                    + untrusted("answer", str(a)),
                    schema=ShortGrade,
                    tier="fast",
                    context={"answer": str(a), "rubric": q["rubric"]},
                )
                ok = g.data.correct
                grading.append({"id": q["id"], "correct": ok, "feedback": g.data.feedback})
            correct += ok
        check.answers, check.grading = list(body.answers), grading
        check.score = round(correct / len(check.quiz), 2)
        check.status = "passed" if check.score >= PASS_MARK else "failed"
        if check.status == "passed":
            plan = (
                await self._s.execute(
                    select(LearningPlan).where(LearningPlan.interview_id == check.interview_id)
                )
            ).scalar_one()
            plan.progress = {
                **(plan.progress or {}),
                check.task_key: {
                    "verified": True,
                    "score": check.score,
                    "at": utcnow().isoformat(),
                },
            }
        await self._s.commit()
        return check

    async def ask(self, user_id: str, body: AskIn) -> str:
        _, task, language = await self._plan_task(user_id, body.interview_id, body.task_key)
        topics = [t for r in task.get("resources", []) for t in r.get("topics", [])]
        history = [
            ChatMessage(role=m["role"], content=str(m["content"])[:2000])
            for m in body.history
            if m.get("role") in ("user", "assistant")
        ]
        res = await self._llm.complete_text(
            task="tutor.ask",
            system=(
                f"You are a Socratic tutor helping someone prepare for interviews. Topic: "
                f"{task['title']} ({', '.join(topics)}). Explain clearly with a concrete "
                f"example, then ask ONE question back to check understanding. Never just "
                f"dump answers to interview questions. Reply in "
                f"{get_language(language).name}, under 180 words."
            ),
            messages=[*history, ChatMessage(role="user", content=body.message)],
            tier="fast",
            context={"message": body.message, "topic": task["title"]},
        )
        return res.text
