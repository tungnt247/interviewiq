"""Background jobs. Each opens its own unit of work and is idempotent (safe to retry)."""

from collections.abc import Awaitable, Callable
from typing import Any

from app.db.base import SessionLocal
from app.infra.queue import TaskQueue, get_queue
from app.infra.storage import get_blob_store
from app.llm.factory import get_llm
from app.modules.documents.service import DocumentService
from app.modules.evaluation.service import EvaluationService
from app.modules.learning.service import LearningService
from app.modules.question_bank.service import QuestionBankService


def _queue(ctx: dict) -> TaskQueue:
    return ctx.get("queue") or get_queue()


async def parse_document(ctx: dict, document_id: str) -> None:
    async with SessionLocal() as s:
        await DocumentService(s, get_blob_store(), _queue(ctx), get_llm()).parse(document_id)
        await s.commit()


async def generate_question_set(ctx: dict, question_set_id: str, count: int = 8) -> None:
    async with SessionLocal() as s:
        await QuestionBankService(s, _queue(ctx), get_llm()).generate(question_set_id, count)
        await s.commit()


async def evaluate_interview(ctx: dict, interview_id: str) -> None:
    async with SessionLocal() as s:
        await EvaluationService(s, _queue(ctx), get_llm()).evaluate(interview_id)


async def build_learning_plan(ctx: dict, interview_id: str) -> None:
    async with SessionLocal() as s:
        await LearningService(s, get_llm()).build(interview_id)


async def post_evaluation(ctx: dict, interview_id: str) -> None:
    """Everything that learns from a finished evaluation. Each step is idempotent."""
    from sqlalchemy import select

    from app.db.models import Evaluation, Interview, QuestionSet
    from app.infra.state_store import get_state_store
    from app.modules.onsite.service import OnsiteService
    from app.modules.practice.service import PracticeService
    from app.modules.stories.service import StoryService

    await build_learning_plan(ctx, interview_id)
    async with SessionLocal() as s:
        ev = (
            await s.execute(select(Evaluation).where(Evaluation.interview_id == interview_id))
        ).scalar_one_or_none()
        iv = await s.get(Interview, interview_id)
        if ev is None or iv is None or ev.status != "done" or ev.post_processed:
            return
        qs = await s.get(QuestionSet, iv.question_set_id)
        llm = get_llm()
        await PracticeService(s, llm).ingest_evaluation(
            iv, ev.question_scores, {q.id: q for q in qs.questions}
        )
        try:
            await StoryService(s, llm).extract_from_interview(iv.id)
        except Exception:  # stories are a bonus — never block the rest
            import logging

            logging.getLogger(__name__).exception("story extraction failed")
        await OnsiteService(s, get_state_store(), _queue(ctx), llm).on_interview_evaluated(iv)
        ev.post_processed = True
        await s.commit()


TASKS: dict[str, Callable[..., Awaitable[Any]]] = {
    "parse_document": parse_document,
    "generate_question_set": generate_question_set,
    "evaluate_interview": evaluate_interview,
    "build_learning_plan": build_learning_plan,
    "post_evaluation": post_evaluation,
}
