"""Self-introduction coach (自己紹介 / self-intro) in the interview language.

Script: generated from the CV (+JD) at the requested length and register.
Practice: the user speaks (browser speech-to-text) or types; we align the transcript with
the script deterministically (coverage, missed passages, pace, fillers) and add a short
coaching note. Note: true phoneme-level pronunciation scoring needs a dedicated service
(e.g. a pronunciation-assessment API); STT mismatches are used here as a proxy."""

import difflib
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.models import SelfIntro
from app.i18n.languages import Language, get_language
from app.llm.base import LLMClient, untrusted
from app.modules.common import owned_document
from app.modules.evaluation.metrics import count_fillers, count_units

MAX_ATTEMPTS_KEPT = 20


class Phrase(BaseModel):
    phrase: str
    meaning: str


class Script(BaseModel):
    text: str
    key_points: list[str] = Field(min_length=1)
    phrases: list[Phrase] = []
    reading: str = Field("", description="Kana / pinyin / romanization when useful")


class Coaching(BaseModel):
    feedback: str
    tips: list[str] = []


class SelfIntroIn(BaseModel):
    cv_id: str | None = None
    jd_id: str | None = None
    language: str = "ja"
    duration_s: int = Field(60, ge=30, le=180)
    formality: Literal["casual", "polite", "formal"] = "formal"


class AttemptIn(BaseModel):
    transcript: str = Field(min_length=1, max_length=6000)
    duration_ms: int | None = Field(None, ge=1000, le=600_000)


def _units(text: str, lang: Language) -> list[str]:
    if lang.speech_unit == "char":
        return [c for c in text if c.strip() and c not in "、。，．！？!?,.「」『』（）()"]
    return [w.strip(".,!?;:\"'()").lower() for w in text.split() if w.strip(".,!?;:\"'()")]


def align(script: str, transcript: str, lang: Language) -> dict:
    """Coverage of the script + the longest missed passages (what to rehearse)."""
    a, b = _units(script, lang), _units(transcript, lang)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    matched = sum(block.size for block in sm.get_matching_blocks())
    joiner = "" if lang.speech_unit == "char" else " "
    missed = [
        joiner.join(a[i1:i2])
        for tag, i1, i2, _, _ in sm.get_opcodes()
        if tag in ("delete", "replace") and i2 - i1 >= (4 if joiner == "" else 2)
    ]
    return {
        "coverage": round(matched / len(a), 2) if a else 0.0,
        "missed": sorted(missed, key=len, reverse=True)[:5],
    }


def key_points_covered(points: list[str], transcript: str, lang: Language) -> list[bool]:
    t = set(_units(transcript, lang))
    out = []
    for p in points:
        u = _units(p, lang)
        out.append(bool(u) and sum(x in t for x in u) / len(u) >= 0.5)
    return out


class SelfIntroService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    async def create(self, user_id: str, body: SelfIntroIn) -> SelfIntro:
        lang = get_language(body.language)
        cv = (
            (await owned_document(self._s, body.cv_id, user_id, "cv")).profile if body.cv_id else {}
        )
        jd = (
            (await owned_document(self._s, body.jd_id, user_id, "jd")).profile if body.jd_id else {}
        )
        target_units = round((sum(lang.pace_range) / 2) * body.duration_s / 60)
        res = await self._llm.complete_json(
            task="selfintro.script",
            system=(
                f"Write a spoken interview self-introduction in {lang.name} "
                f"({body.formality} register; for Japanese formal = 敬語), about "
                f"{target_units} {lang.speech_unit}s ({body.duration_s}s). Use only facts "
                f"from the CV; tailor emphasis to the job. List 3-5 key points, useful "
                f"phrases with meanings in Vietnamese, and a reading aid if helpful."
            ),
            prompt=f"CV: {cv}\nJob: {jd}",
            schema=Script,
            tier="smart",
            context={"language": lang.code, "units": target_units, "cv": cv},
        )
        intro = SelfIntro(
            user_id=user_id,
            language=lang.code,
            duration_s=body.duration_s,
            register=body.formality,
            script=res.data.model_dump(),
            attempts=[],
        )
        self._s.add(intro)
        await self._s.commit()
        return intro

    async def get(self, user_id: str, intro_id: str) -> SelfIntro:
        x = (
            await self._s.execute(
                select(SelfIntro).where(SelfIntro.id == intro_id, SelfIntro.user_id == user_id)
            )
        ).scalar_one_or_none()
        if x is None:
            raise NotFound("Self-introduction not found")
        return x

    async def list_for(self, user_id: str) -> list[SelfIntro]:
        return list(
            (
                await self._s.execute(
                    select(SelfIntro)
                    .where(SelfIntro.user_id == user_id)
                    .order_by(SelfIntro.created_at.desc())
                )
            ).scalars()
        )

    async def attempt(self, user_id: str, intro_id: str, body: AttemptIn) -> dict:
        intro = await self.get(user_id, intro_id)
        lang = get_language(intro.language)
        al = align(intro.script["text"], body.transcript, lang)
        covered = key_points_covered(intro.script["key_points"], body.transcript, lang)
        units = count_units(body.transcript, lang)
        pace = round(units / (body.duration_ms / 60000)) if body.duration_ms else None
        lo, hi = lang.pace_range
        coach = await self._llm.complete_json(
            task="selfintro.feedback",
            system=(
                "You coach interview self-introductions. Be specific and encouraging; "
                "mention at most 3 things to fix. Reply in Vietnamese."
            ),
            prompt=(
                f"Script: {intro.script['text']}\nCoverage {al['coverage']}, missed: "
                f"{al['missed']}, pace {pace}/min\n" + untrusted("spoken", body.transcript)
            ),
            schema=Coaching,
            tier="fast",
            context={"coverage": al["coverage"], "missed": al["missed"]},
        )
        attempt = {
            **al,
            "transcript": body.transcript,
            "duration_ms": body.duration_ms,
            "key_points": [
                {"point": p, "covered": c}
                for p, c in zip(intro.script["key_points"], covered, strict=True)
            ],
            "pace_per_min": pace,
            "pace_flag": None
            if pace is None
            else "slow"
            if pace < lo
            else "fast"
            if pace > hi
            else "ok",
            "fillers": count_fillers(body.transcript, lang),
            "duration_vs_target": round(body.duration_ms / 1000 / intro.duration_s, 2)
            if body.duration_ms
            else None,
            **coach.data.model_dump(),
        }
        intro.attempts = [*intro.attempts, attempt][-MAX_ATTEMPTS_KEPT:]
        await self._s.commit()
        return attempt
