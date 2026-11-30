"""Single source of truth for scoring one answer against the rubric.

Used by the post-interview evaluation, question retakes and daily drills, so a "4" means
the same thing everywhere (and mastery estimates stay consistent).
"""

import json
from typing import Any

from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.interviewers.styles import InterviewStyle
from app.llm.base import LLMClient, LLMResult, untrusted
from app.modules.evaluation.schemas import QuestionScore


def score_system(
    domain: str, level: str, language: str, style: InterviewStyle | None = None
) -> str:
    pack = get_domain(domain)
    lang = get_language(language)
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
        f"{language_focus} Write strengths, improvements and better_answer in {lang.name}."
        + (
            f" Interview style was '{style.name['en']}'. {style.evaluation_note}"
            if style and style.evaluation_note
            else ""
        )
        + " The rubric is the same for every interviewer and style, so scores stay comparable."
    )


async def score_answer(
    llm: LLMClient,
    *,
    domain: str,
    level: str,
    language: str,
    question: dict[str, Any],
    exchange: list[dict],
    style: InterviewStyle | None = None,
    extra_context: str = "",
) -> LLMResult[QuestionScore]:
    """question: {text, type, competency, difficulty, expected_points, extra}."""
    answer = "\n".join(e["text"] for e in exchange if e["role"] == "candidate")
    prompt = (
        f"Question ({question.get('type')}, competency={question.get('competency')}, "
        f"difficulty={question.get('difficulty')}):\n{question['text']}\n"
        f"Extra: {json.dumps(question.get('extra') or {}, ensure_ascii=False)}\n"
        f"Expected points: {json.dumps(question.get('expected_points') or [])}\n"
        + (f"\n{extra_context}\n" if extra_context else "")
        + "\n"
        + untrusted("exchange", json.dumps(exchange, ensure_ascii=False))
    )
    return await llm.complete_json(
        task="evaluation.score_question",
        system=score_system(domain, level, language, style),
        prompt=prompt,
        schema=QuestionScore,
        tier="smart",
        context={"answer": answer, "expected_points": question.get("expected_points") or []},
    )
