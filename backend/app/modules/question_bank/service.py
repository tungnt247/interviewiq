import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, Unprocessable
from app.db.models import Document, Question, QuestionSet
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.infra.queue import TaskQueue
from app.interviewers.personas import get_persona, recommend_persona
from app.interviewers.styles import get_style, question_count, question_mix
from app.llm.base import LLMClient
from app.modules.documents.repository import DocumentRepository
from app.modules.question_bank import prompts
from app.modules.question_bank.schemas import (
    CreateQuestionSetRequest,
    GeneratedQuestionSet,
    MatchAnalysis,
)

log = logging.getLogger(__name__)


class QuestionBankService:
    def __init__(self, session: AsyncSession, queue: TaskQueue, llm: LLMClient) -> None:
        self._s = session
        self._queue = queue
        self._llm = llm
        self._docs = DocumentRepository(session)

    async def create(self, user_id: str, req: CreateQuestionSetRequest) -> QuestionSet:
        pack = get_domain(req.domain)
        get_language(req.language)
        if req.secondary_language:
            get_language(req.secondary_language)
        if pack.requires_secondary_language and not req.secondary_language:
            raise Unprocessable(
                f"Domain '{pack.key}' needs secondary_language "
                "(e.g. language=ja, secondary_language=vi)"
            )
        if req.target_level and req.target_level not in pack.levels:
            raise Unprocessable(f"target_level must be one of {', '.join(pack.levels)}")

        docs = {}
        for doc_id, kind in ((req.cv_id, "cv"), (req.jd_id, "jd")):
            if doc_id:
                doc = await self._docs.get_for_user(doc_id, user_id)
                if doc is None or doc.kind != kind:
                    raise NotFound(f"{kind.upper()} {doc_id} not found")
                if doc.status != "parsed":
                    raise Unprocessable(f"{kind.upper()} is not parsed yet (status={doc.status})")
                docs[kind] = doc.profile or {}

        jd = docs.get("jd", {})
        if req.persona:
            persona = get_persona(req.persona)
            if not persona.supports(pack.key, req.language):
                raise Unprocessable(
                    f"Interviewer '{persona.key}' does not run {pack.key} interviews in "
                    f"{req.language}. See GET /meta/interviewers?domain={pack.key}"
                    f"&language={req.language}"
                )
        else:
            persona = recommend_persona(
                pack.key, req.language, jd.get("title"), req.target_level or jd.get("seniority")
            )
        style = get_style(req.style or persona.default_style)

        qs = QuestionSet(
            user_id=user_id,
            cv_id=req.cv_id,
            jd_id=req.jd_id,
            domain=pack.key,
            language=req.language,
            secondary_language=req.secondary_language,
            target_level=req.target_level,
            persona=persona.key,
            style=style.key,
        )
        self._s.add(qs)
        await self._s.commit()
        await self._queue.enqueue(
            "generate_question_set",
            job_id=f"qs:{qs.id}",
            question_set_id=qs.id,
            count=question_count(req.question_count, style),
        )
        return await self.get(qs.id, user_id)

    async def get(self, qs_id: str, user_id: str) -> QuestionSet:
        res = await self._s.execute(
            select(QuestionSet)
            .where(QuestionSet.id == qs_id, QuestionSet.user_id == user_id)
            .execution_options(populate_existing=True)
        )
        qs = res.scalar_one_or_none()
        if qs is None:
            raise NotFound("Question set not found")
        return qs

    async def list_for_user(self, user_id: str, limit: int, offset: int) -> list[QuestionSet]:
        res = await self._s.execute(
            select(QuestionSet)
            .where(QuestionSet.user_id == user_id)
            .order_by(QuestionSet.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(res.scalars())

    # ---------------------------------------------------------------- worker side
    async def generate(self, qs_id: str, count: int) -> None:
        qs = await self._s.get(QuestionSet, qs_id)
        if qs is None or qs.status == "ready":
            return
        try:
            pack = get_domain(qs.domain)
            lang = get_language(qs.language)
            secondary = get_language(qs.secondary_language) if qs.secondary_language else None
            cv = await self._profile(qs.cv_id)
            jd = await self._profile(qs.jd_id)
            level = (
                qs.target_level
                or (jd or {}).get("seniority")
                or (cv or {}).get("seniority")
                or "junior"
            )

            cv_skills = [s["name"] for s in (cv or {}).get("skills", [])]
            jd_skills = (jd or {}).get("required_skills", [])
            match = await self._llm.complete_json(
                task="question_bank.match",
                system=prompts.match_system(pack),
                prompt=f"Candidate:\n{json.dumps(cv or {}, ensure_ascii=False)}\n\n"
                f"Job:\n{json.dumps(jd or {}, ensure_ascii=False)}",
                schema=MatchAnalysis,
                tier="fast",
                context={
                    "cv_skills": cv_skills,
                    "jd_skills": jd_skills,
                    "level": level,
                    "competencies": pack.competency_keys,
                },
            )
            match_data = match.data.model_dump()

            persona = get_persona(qs.persona)
            style = get_style(qs.style)
            mix = question_mix(
                pack.question_mix, persona.question_type_bias, style, pack.question_type_keys
            )
            # Persona focus first, then the match's focus, then the rest of the pack.
            focus = sorted(
                pack.competency_keys,
                key=lambda k: (
                    -persona.focus_competencies.get(k, 1.0),
                    k not in match_data.get("focus_competencies", []),
                ),
            )
            gen = await self._llm.complete_json(
                task="question_bank.generate",
                system=prompts.generate_system(pack, lang, secondary, persona, style),
                prompt=prompts.generate_prompt(
                    count=count,
                    level=level,
                    mix=mix,
                    match=match_data,
                    cv=cv,
                    jd=jd,
                    focus=focus[:3],
                    difficulty_shift=style.difficulty_shift,
                ),
                schema=GeneratedQuestionSet,
                tier="smart",
                context={
                    "count": count,
                    "mix": mix,
                    "question_types": list(mix),
                    "competencies": focus,
                    "difficulty_shift": style.difficulty_shift,
                    "language": qs.language,
                    "secondary_language": qs.secondary_language,
                    **match_data,
                },
            )
            valid_types, valid_comps = set(pack.question_type_keys), set(pack.competency_keys)
            for pos, q in enumerate(gen.data.questions[:count]):
                if q.type not in valid_types or q.competency not in valid_comps:
                    log.warning("dropping off-schema question", extra={"job": "qs"})
                    continue
                self._s.add(Question(question_set_id=qs.id, position=pos, **q.model_dump()))

            qs.match_analysis = match_data
            qs.target_level = level
            qs.status = "ready"
            qs.error = None
        except Exception as exc:
            log.exception("question generation failed", extra={"job": "generate_question_set"})
            qs.status = "failed"
            qs.error = str(exc)[:500]

    async def _profile(self, doc_id: str | None) -> dict | None:
        if not doc_id:
            return None
        doc: Document | None = await self._docs.get_internal(doc_id)
        return doc.profile if doc else None
