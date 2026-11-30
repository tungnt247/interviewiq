"""Small shared helpers for feature modules (ownership checks, latest context)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound
from app.db.models import Document, Evaluation, Interview, QuestionSet


async def owned_interview(s: AsyncSession, interview_id: str, user_id: str) -> Interview:
    iv = (
        await s.execute(
            select(Interview).where(Interview.id == interview_id, Interview.user_id == user_id)
        )
    ).scalar_one_or_none()
    if iv is None:
        raise NotFound("Interview not found")
    return iv


async def evaluation_for(s: AsyncSession, interview_id: str) -> Evaluation:
    ev = (
        await s.execute(select(Evaluation).where(Evaluation.interview_id == interview_id))
    ).scalar_one_or_none()
    if ev is None or ev.status != "done":
        raise Conflict("Interview has not been scored yet")
    return ev


async def owned_document(s: AsyncSession, doc_id: str, user_id: str, kind: str) -> Document:
    doc = (
        await s.execute(select(Document).where(Document.id == doc_id, Document.user_id == user_id))
    ).scalar_one_or_none()
    if doc is None or doc.kind != kind:
        raise NotFound(f"{kind.upper()} not found")
    if doc.status != "parsed":
        raise Conflict(f"{kind.upper()} is not parsed yet")
    return doc


async def latest_context(s: AsyncSession, user_id: str) -> tuple[str, str, str]:
    """(domain, language, level) from the user's most recent question set; sane defaults."""
    qs = (
        await s.execute(
            select(QuestionSet)
            .where(QuestionSet.user_id == user_id)
            .order_by(QuestionSet.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if qs is None:
        return "it", "vi", "junior"
    return qs.domain, qs.language, qs.target_level or "junior"
