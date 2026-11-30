import json

from app.domains.base import DomainPack
from app.i18n.languages import Language
from app.interviewers.personas import Persona
from app.interviewers.styles import InterviewStyle

_ANSWER_LENGTH = {
    "short": "answerable in 30-60 seconds",
    "normal": "answerable in 2-4 minutes",
    "long": "open enough for a 5-8 minute discussion",
}


def match_system(pack: DomainPack) -> str:
    return (
        f"You are a hiring expert for {pack.name}. Compare the candidate profile with the "
        "job profile. Be honest: a skill counts as matched only if the CV gives evidence. "
        f"focus_competencies must be keys from: {', '.join(pack.competency_keys)}."
    )


def generate_system(
    pack: DomainPack,
    lang: Language,
    secondary: Language | None,
    persona: Persona,
    style: InterviewStyle,
) -> str:
    comps = "\n".join(f"- {c.key}: {c.name} — {c.description}" for c in pack.competencies)
    types = "\n".join(f"- {t.key}: {t.description}" for t in pack.question_types)
    bilingual = (
        f"\nThis is a bilingual interview: the interviewer speaks {lang.name}; "
        f"interpretation tasks go between {lang.name} and {secondary.name}."
        if secondary
        else ""
    )
    return (
        f"You are {persona.display_name}, {persona.title('en')} — {persona.company_context} "
        f"Expertise: {persona.expertise} Personality: {persona.personality}\n"
        f"Domain context: {pack.interviewer_persona}\n"
        "Ask the questions THIS expert would ask, from their angle of expertise.\n"
        f"Interview style: {style.name['en']} — {style.description['en']} "
        f"{style.question_prompt} Each question should be "
        f"{_ANSWER_LENGTH[style.expected_answer]}.\n\n"
        f"Write interview questions in {lang.name} ({lang.native_name}) — natural spoken "
        f"language, as the interviewer would say them aloud (no markdown, no numbering)."
        f"{bilingual}\n\nCompetencies (use these keys):\n{comps}\n\n"
        f"Question types (use these keys):\n{types}\n\nGuidelines: {pack.question_guidelines}\n"
        "expected_points and follow_ups are for the evaluator and may be in English."
    )


def generate_prompt(
    *,
    count: int,
    level: str,
    mix: dict[str, float],
    match: dict,
    cv: dict | None,
    jd: dict | None,
    focus: list[str],
    difficulty_shift: int = 0,
) -> str:
    shift = (
        f" Shift difficulty by {difficulty_shift:+d} from the level's usual range "
        "(stay within 1-5)."
        if difficulty_shift
        else ""
    )
    return (
        f"Create exactly {count} questions for a {level} candidate, ordered from warm-up to "
        f"hardest.{shift} Target question-type mix: {json.dumps(mix)}. "
        f"Emphasise these competencies: {', '.join(focus)}.\n\n"
        f"Match analysis:\n{json.dumps(match, ensure_ascii=False)}\n\n"
        f"Candidate profile:\n{json.dumps(cv or {}, ensure_ascii=False)}\n\n"
        f"Job profile:\n{json.dumps(jd or {}, ensure_ascii=False)}"
    )
