"""CV Doctor: improve the CV for a JD using what the candidate actually SAID in interviews.

Hard rule: no invented experience. Every suggestion must quote evidence from the CV or the
candidate's own interview answers; the server re-checks the quote against those sources and
drops anything it can't find (counted in `dropped_ungrounded`)."""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.models import CvReview, Interview, InterviewTurn
from app.i18n.languages import get_language
from app.llm.base import LLMClient, untrusted
from app.modules.common import owned_document

GROUNDING_THRESHOLD = 0.8


class Suggestion(BaseModel):
    kind: Literal["add", "rewrite", "remove", "reorder"]
    section: str
    original: str = Field("", description="Exact CV text being changed (rewrite/remove)")
    suggestion: str
    evidence: str = Field(description="Verbatim quote from the CV or interview answers")
    source: Literal["cv", "interview"]
    jd_requirement: str = ""


class CvAdvice(BaseModel):
    summary: str
    suggestions: list[Suggestion] = []


class CvDoctorIn(BaseModel):
    cv_id: str
    jd_id: str | None = None
    interview_ids: list[str] | None = Field(None, max_length=5)
    language: str = "vi"


def _tokens(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", s).lower()
    words = re.findall(r"\w+", s)
    # CJK has no spaces: fall back to characters.
    return words if len(words) > 1 or not s.strip() else [c for c in s if c.strip()]


def grounded(evidence: str, corpus: str) -> bool:
    """Evidence counts if ≥80% of its tokens appear in order-insensitive form in a corpus
    window — tolerant to small paraphrase/punctuation, strict against invention."""
    ev = _tokens(evidence)
    if len(ev) < 3:
        return False
    corpus_tokens = set(_tokens(corpus))
    return sum(t in corpus_tokens for t in ev) / len(ev) >= GROUNDING_THRESHOLD


class CvDoctorService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    async def review(self, user_id: str, body: CvDoctorIn) -> CvReview:
        cv = await owned_document(self._s, body.cv_id, user_id, "cv")
        jd = (await owned_document(self._s, body.jd_id, user_id, "jd")) if body.jd_id else None
        q = select(Interview).where(Interview.user_id == user_id, Interview.status == "evaluated")
        if body.interview_ids:
            q = q.where(Interview.id.in_(body.interview_ids))
        ivs = list(
            (await self._s.execute(q.order_by(Interview.created_at.desc()).limit(3))).scalars()
        )
        if body.interview_ids and len(ivs) != len(set(body.interview_ids)):
            raise NotFound("Interview not found")
        answers = (
            [
                t.content
                for t in (
                    await self._s.execute(
                        select(InterviewTurn).where(
                            InterviewTurn.interview_id.in_([i.id for i in ivs]),
                            InterviewTurn.role == "candidate",
                        )
                    )
                ).scalars()
            ]
            if ivs
            else []
        )
        interview_text = "\n".join(answers)
        cv_text = cv.text or ""

        res = await self._llm.complete_json(
            task="cvdoctor.review",
            system=(
                "You are a CV coach for tech roles. Improve the CV for the job using ONLY "
                "facts from the CV or the candidate's interview answers. Never invent "
                "experience, numbers or technologies. For every suggestion quote the "
                "evidence verbatim and say its source. Prioritise things the candidate "
                "demonstrated in interviews that are missing or weak on the CV. Write "
                f"suggestions in {get_language(body.language).name}."
            ),
            prompt=(
                f"Job: {jd.profile if jd else {}}\n"
                + untrusted("cv", cv_text[:12000])
                + "\n"
                + untrusted("interview_answers", interview_text[:12000])
            ),
            schema=CvAdvice,
            tier="smart",
            context={
                "cv": cv_text,
                "answers": answers,
                "jd_skills": (jd.profile or {}).get("required_skills", []) if jd else [],
            },
        )
        kept, dropped = [], 0
        for s in res.data.suggestions:
            corpus = cv_text if s.source == "cv" else interview_text
            ok = grounded(s.evidence, corpus)
            if ok and s.kind in ("rewrite", "remove") and s.original:
                ok = grounded(s.original, cv_text)
            if ok:
                kept.append(s.model_dump())
            else:
                dropped += 1
        review = CvReview(
            user_id=user_id,
            cv_id=cv.id,
            jd_id=jd.id if jd else None,
            interview_ids=[i.id for i in ivs],
            suggestions=kept,
            dropped_ungrounded=dropped,
            summary=res.data.summary,
        )
        self._s.add(review)
        await self._s.commit()
        return review

    async def list_for(self, user_id: str) -> list[CvReview]:
        return list(
            (
                await self._s.execute(
                    select(CvReview)
                    .where(CvReview.user_id == user_id)
                    .order_by(CvReview.created_at.desc())
                )
            ).scalars()
        )
