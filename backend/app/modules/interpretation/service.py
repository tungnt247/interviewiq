"""Comtor Interpretation Lab: glossary from the JD, realistic project passages, consecutive
interpretation attempts scored for meaning (back-translation), terminology, fluency,
register and latency.

Deterministic parts (term hits, latency, pace) are computed in code so they're stable and
explainable; the LLM judges meaning preservation and register."""

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, Unprocessable
from app.db.models import Glossary, InterpretationSession
from app.i18n.languages import get_language
from app.llm.base import LLMClient, untrusted
from app.modules.common import owned_document
from app.modules.evaluation.metrics import count_units

CATEGORIES = ("spec", "bug", "test", "release", "schedule", "estimate", "meeting", "general")

# Built-in starter vocabulary (ja ↔ vi); the JD-specific glossary is added on top.
SEED_JA_VI = [
    {
        "term": "仕様変更",
        "reading": "しようへんこう",
        "translation": "thay đổi đặc tả",
        "category": "spec",
    },
    {"term": "不具合", "reading": "ふぐあい", "translation": "lỗi", "category": "bug"},
    {"term": "納期", "reading": "のうき", "translation": "hạn giao hàng", "category": "schedule"},
    {"term": "見積もり", "reading": "みつもり", "translation": "ước lượng", "category": "estimate"},
    {
        "term": "結合テスト",
        "reading": "けつごうテスト",
        "translation": "kiểm thử tích hợp",
        "category": "test",
    },
    {
        "term": "本番環境",
        "reading": "ほんばんかんきょう",
        "translation": "môi trường production",
        "category": "release",
    },
    {
        "term": "影響範囲",
        "reading": "えいきょうはんい",
        "translation": "phạm vi ảnh hưởng",
        "category": "spec",
    },
    {"term": "対応", "reading": "たいおう", "translation": "xử lý", "category": "general"},
]


class Term(BaseModel):
    term: str
    reading: str = ""
    translation: str
    category: str = "general"
    note: str = ""


class Terms(BaseModel):
    terms: list[Term] = Field(min_length=1)


class Passage(BaseModel):
    source_text: str
    reference: str = Field(description="A good reference interpretation")
    key_terms: list[Term] = []
    context: str = ""


class Passages(BaseModel):
    passages: list[Passage] = Field(min_length=1)


class Mistranslation(BaseModel):
    source: str
    wrong: str
    better: str


class InterpScore(BaseModel):
    accuracy: int = Field(ge=1, le=5, description="Meaning preserved")
    fluency: int = Field(ge=1, le=5)
    formality: int = Field(ge=1, le=5, description="Politeness / business register")
    omissions: list[str] = []
    additions: list[str] = []
    mistranslations: list[Mistranslation] = []
    register_notes: list[str] = []
    back_translation: str = Field("", description="The attempt translated back literally")
    better_version: str = ""


class GlossaryIn(BaseModel):
    source_language: str = "ja"
    target_language: str = "vi"
    jd_id: str | None = None
    topic: str = Field("", max_length=200)
    count: int = Field(25, ge=5, le=60)


class SessionIn(BaseModel):
    source_language: str = "ja"
    target_language: str = "vi"
    level: Literal["basic", "intermediate", "business", "advanced"] = "business"
    topic: str = Field("thay đổi đặc tả và lịch release", max_length=200)
    count: int = Field(5, ge=2, le=10)
    glossary_id: str | None = None


class AttemptIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    latency_ms: int | None = Field(
        None, ge=0, le=120_000, description="Passage end → first word spoken"
    )
    duration_ms: int | None = Field(None, ge=0, le=600_000)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    return re.sub(r"[\s\W_]+", " ", s).strip()


def term_hits(text: str, terms: list[dict]) -> tuple[list[str], list[str]]:
    t = f" {_norm(text)} "
    hit, miss = [], []
    for term in terms:
        tr = _norm(term["translation"])
        # Word-boundary match for spaced scripts; spaceless match covers CJK targets.
        found = tr and (f" {tr} " in t or (" " not in tr and tr in t.replace(" ", "")))
        (hit if found else miss).append(term["term"])
    return hit, miss


def latency_label(ms: int | None) -> str | None:
    if ms is None:
        return None
    return "fast" if ms <= 1500 else "ok" if ms <= 3000 else "slow"


class InterpretationService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    # ------------------------------------------------------------------ glossary
    async def create_glossary(self, user_id: str, body: GlossaryIn) -> Glossary:
        src, tgt = get_language(body.source_language), get_language(body.target_language)
        if src.code == tgt.code:
            raise Unprocessable("Source and target languages must differ")
        jd = (
            (await owned_document(self._s, body.jd_id, user_id, "jd")).profile
            if body.jd_id
            else None
        )
        res = await self._llm.complete_json(
            task="interpretation.glossary",
            system=(
                f"You build IT-project glossaries for interpreters ({src.name} → "
                f"{tgt.name}). Prefer terms actually used in offshore projects "
                f"(specs, bugs, testing, release, estimation, meetings). Categories: "
                f"{', '.join(CATEGORIES)}. Give readings for Japanese/Chinese terms."
            ),
            prompt=f"Job: {jd or {}}\nTopic: {body.topic}\nNumber of terms: {body.count}",
            schema=Terms,
            tier="fast",
            context={"count": body.count, "src": src.code, "tgt": tgt.code},
        )
        terms = [t.model_dump() for t in res.data.terms[: body.count]]
        if (src.code, tgt.code) == ("ja", "vi"):
            known = {t["term"] for t in terms}
            terms = [*terms, *(t for t in SEED_JA_VI if t["term"] not in known)]
        g = Glossary(
            user_id=user_id,
            source_language=src.code,
            target_language=tgt.code,
            title=(jd or {}).get("title") or body.topic or f"{src.code}→{tgt.code}",
            jd_id=body.jd_id,
            terms=terms,
        )
        self._s.add(g)
        await self._s.commit()
        return g

    async def glossaries(self, user_id: str) -> list[Glossary]:
        return list(
            (
                await self._s.execute(
                    select(Glossary)
                    .where(Glossary.user_id == user_id)
                    .order_by(Glossary.created_at.desc())
                )
            ).scalars()
        )

    async def _glossary(self, user_id: str, gid: str) -> Glossary:
        g = (
            await self._s.execute(
                select(Glossary).where(Glossary.id == gid, Glossary.user_id == user_id)
            )
        ).scalar_one_or_none()
        if g is None:
            raise NotFound("Glossary not found")
        return g

    # ------------------------------------------------------------------ sessions
    async def create_session(self, user_id: str, body: SessionIn) -> InterpretationSession:
        src, tgt = get_language(body.source_language), get_language(body.target_language)
        if src.code == tgt.code:
            raise Unprocessable("Source and target languages must differ")
        glossary = await self._glossary(user_id, body.glossary_id) if body.glossary_id else None
        vocab = (glossary.terms if glossary else [])[:40]
        res = await self._llm.complete_json(
            task="interpretation.passages",
            system=(
                f"Write {body.count} short spoken passages (2-4 sentences) in {src.name} "
                f"that a client would say in an offshore IT project meeting, at "
                f"{body.level} level, on: {body.topic}. Use the glossary terms naturally. "
                f"For each give a reference interpretation in {tgt.name} and the key "
                f"terms used."
            ),
            prompt=f"Glossary: {vocab}",
            schema=Passages,
            tier="smart",
            context={"count": body.count, "src": src.code, "tgt": tgt.code, "vocab": vocab},
        )
        items = [
            {"index": i, **p.model_dump(), "attempts": []}
            for i, p in enumerate(res.data.passages[: body.count])
        ]
        sess = InterpretationSession(
            user_id=user_id,
            source_language=src.code,
            target_language=tgt.code,
            level=body.level,
            topic=body.topic,
            glossary_id=body.glossary_id,
            items=items,
        )
        self._s.add(sess)
        await self._s.commit()
        return sess

    async def get_session(self, user_id: str, sid: str) -> InterpretationSession:
        s = (
            await self._s.execute(
                select(InterpretationSession).where(
                    InterpretationSession.id == sid, InterpretationSession.user_id == user_id
                )
            )
        ).scalar_one_or_none()
        if s is None:
            raise NotFound("Session not found")
        return s

    async def sessions(self, user_id: str) -> list[InterpretationSession]:
        return list(
            (
                await self._s.execute(
                    select(InterpretationSession)
                    .where(InterpretationSession.user_id == user_id)
                    .order_by(InterpretationSession.created_at.desc())
                    .limit(50)
                )
            ).scalars()
        )

    async def attempt(self, user_id: str, sid: str, idx: int, body: AttemptIn) -> dict:
        sess = await self.get_session(user_id, sid)
        if not 0 <= idx < len(sess.items):
            raise NotFound("Passage not found")
        item = dict(sess.items[idx])
        tgt = get_language(sess.target_language)
        res = await self._llm.complete_json(
            task="interpretation.score",
            system=(
                f"You assess consecutive interpretation from "
                f"{get_language(sess.source_language).name} into {tgt.name} for an IT "
                f"project. Judge whether every meaning unit is preserved (omissions, "
                f"additions, mistranslations), fluency and business register. Give a "
                f"literal back-translation of the attempt and a better version."
            ),
            prompt=(
                f"Source: {item['source_text']}\nReference: {item['reference']}\n"
                + untrusted("attempt", body.text)
            ),
            schema=InterpScore,
            tier="smart",
            context={"attempt": body.text, "reference": item["reference"]},
        )
        hit, miss = term_hits(body.text, item.get("key_terms", []))
        units = count_units(body.text, tgt)
        pace = round(units / (body.duration_ms / 60000)) if body.duration_ms else None
        score = res.data.model_dump()
        overall = round((score["accuracy"] * 2 + score["fluency"] + score["formality"]) / 4, 2)
        attempt = {
            "text": body.text,
            "latency_ms": body.latency_ms,
            "latency": latency_label(body.latency_ms),
            "duration_ms": body.duration_ms,
            "pace_per_min": pace,
            "terms_hit": hit,
            "terms_missed": miss,
            "term_rate": round(len(hit) / (len(hit) + len(miss)), 2) if hit or miss else None,
            "overall": overall,
            **score,
        }
        item["attempts"] = [*item.get("attempts", []), attempt]
        items = list(sess.items)
        items[idx] = item
        sess.items = items
        await self._s.commit()
        return attempt

    async def stats(self, user_id: str) -> dict:
        attempts = [
            a
            for s in await self.sessions(user_id)
            for it in s.items
            for a in it.get("attempts", [])
        ]

        def avg(key: str) -> float | None:
            vals = [a[key] for a in attempts if a.get(key) is not None]
            return round(sum(vals) / len(vals), 2) if vals else None

        return {
            "attempts": len(attempts),
            "overall": avg("overall"),
            "accuracy": avg("accuracy"),
            "term_rate": avg("term_rate"),
            "latency_ms": avg("latency_ms"),
            "recent": [a["overall"] for a in attempts][-20:],
        }
