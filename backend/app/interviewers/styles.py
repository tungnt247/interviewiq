"""Interview styles ("style phỏng vấn") — HOW the interview is run.

A style is a policy, enforced partly by code (follow-up limits, hints, acknowledgements,
question count/mix) and partly by prompt (tone). Enforcing the important parts in code
keeps behaviour predictable even when the LLM drifts.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.core.errors import Unprocessable


@dataclass(frozen=True)
class InterviewStyle:
    key: str
    name: dict[str, str]  # {"vi": …, "en": …} for pickers
    description: dict[str, str]
    max_follow_ups: int
    min_follow_ups: int = 0  # force at least N probes per question (deep-dive, stress)
    allow_hints: bool = False  # candidate stuck → give a nudge instead of moving on
    acknowledgement: Literal["warm", "neutral", "none"] = "neutral"
    difficulty_shift: int = 0
    count_multiplier: float = 1.0
    # Question types to favour (filtered to the domain pack's types; others keep a floor).
    favour_types: tuple[str, ...] = ()
    expected_answer: Literal["short", "normal", "long"] = "normal"
    tts_rate: float = 1.0  # speaking-rate hint for TTS providers that support it
    decision_prompt: str = ""
    question_prompt: str = ""
    evaluation_note: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)


STYLES: dict[str, InterviewStyle] = {
    s.key: s
    for s in [
        InterviewStyle(
            key="supportive",
            name={"vi": "Thân thiện, hỗ trợ", "en": "Supportive"},
            description={
                "vi": "Nhịp chậm, có gợi ý khi bí — hợp người mới hoặc lần đầu luyện.",
                "en": "Relaxed pace with hints when stuck — great for first practice.",
            },
            max_follow_ups=1,
            allow_hints=True,
            acknowledgement="warm",
            difficulty_shift=-1,
            tts_rate=0.95,
            decision_prompt="Be encouraging. If the candidate is stuck or says they don't know, "
            "use action 'hint': give a small nudge (never the answer).",
            question_prompt="Start with confidence-building warm-ups; keep wording simple.",
            evaluation_note="Hints were offered; note where the candidate needed one.",
        ),
        InterviewStyle(
            key="standard",
            name={"vi": "Chuyên nghiệp (chuẩn)", "en": "Standard professional"},
            description={
                "vi": "Giống một buổi phỏng vấn thật thông thường.",
                "en": "A typical real-world interview.",
            },
            max_follow_ups=2,
        ),
        InterviewStyle(
            key="deep_dive",
            name={"vi": "Đào sâu kỹ thuật", "en": "Technical deep-dive"},
            description={
                "vi": "Hỏi 'tại sao', trade-off, edge case, khi scale x10. Ít câu, rất sâu.",
                "en": "Why, trade-offs, edge cases, 10x scale. Fewer questions, more depth.",
            },
            max_follow_ups=3,
            min_follow_ups=1,
            difficulty_shift=1,
            count_multiplier=0.75,
            favour_types=(
                "technical",
                "system_design",
                "problem_solving",
                "experience",
                "interpretation",
                "translation_terms",
            ),
            expected_answer="long",
            decision_prompt="Always probe at least once: ask why, alternatives, trade-offs, "
            "failure modes or behaviour at larger scale.",
            question_prompt="Prefer open questions that allow several layers of follow-up.",
        ),
        InterviewStyle(
            key="behavioral",
            name={"vi": "Behavioral (STAR)", "en": "Behavioral (STAR)"},
            description={
                "vi": "Tập trung kinh nghiệm thực tế, teamwork, xử lý xung đột theo STAR.",
                "en": "Real experience, teamwork and conflict, using the STAR format.",
            },
            max_follow_ups=2,
            favour_types=("behavioral", "experience", "situational", "self_introduction"),
            decision_prompt="Check the answer covers Situation, Task, Action (the candidate's "
            "own actions) and Result (measurable). Follow up on the missing part.",
            question_prompt="Ask for specific past situations, not hypotheticals.",
            evaluation_note="Assess STAR completeness and ownership ('I' vs 'we').",
        ),
        InterviewStyle(
            key="rapid_fire",
            name={"vi": "Hỏi nhanh", "en": "Rapid-fire"},
            description={
                "vi": "Nhiều câu ngắn, không hỏi thêm — luyện phản xạ và kiến thức nền.",
                "en": "Many short questions, no follow-ups — reflexes and fundamentals.",
            },
            max_follow_ups=0,
            acknowledgement="none",
            count_multiplier=1.75,
            favour_types=("technical", "translation_terms"),
            expected_answer="short",
            tts_rate=1.1,
            question_prompt="Short, crisp questions answerable in 30-60 seconds.",
            evaluation_note="Answers are expected to be short; judge correctness and precision, "
            "not depth.",
        ),
        InterviewStyle(
            key="stress",
            name={"vi": "Áp lực / phản biện", "en": "Pressure / challenging"},
            description={
                "vi": "Interviewer phản biện, hỏi dồn, ít phản hồi — luyện giữ bình tĩnh. "
                "Có thể dừng bất cứ lúc nào.",
                "en": "Challenging, terse interviewer who pushes back — practise "
                "composure. You can stop at any time.",
            },
            max_follow_ups=3,
            min_follow_ups=1,
            acknowledgement="none",
            difficulty_shift=1,
            tts_rate=1.05,
            decision_prompt="Play devil's advocate: challenge assumptions, ask for evidence, "
            "point out weaknesses in the answer. Challenge the answer, never the "
            "person; stay professional and respectful at all times.",
            question_prompt="Include questions that invite pushback.",
            evaluation_note="Also note composure and how the candidate defended or revised "
            "their position under pushback.",
            tags=("intense",),
        ),
        InterviewStyle(
            key="live_coding",
            name={"vi": "Live coding", "en": "Live coding"},
            description={
                "vi": "Viết code trong editor, chạy test ngay, rồi giải thích lựa chọn — "
                "kèm bảng vẽ cho câu thiết kế.",
                "en": "Code in the editor, run tests, then explain your choices — with a "
                "whiteboard for design questions.",
            },
            max_follow_ups=2,
            count_multiplier=0.5,
            expected_answer="long",
            favour_types=("coding", "system_design", "problem_solving"),
            decision_prompt="Ask about complexity, edge cases and how the code could fail or "
            "scale. Refer to their actual code.",
            question_prompt="Coding tasks must be solvable in 15-20 minutes with clear tests.",
            evaluation_note="Weigh correctness (tests) and the reasoning about complexity and "
            "edge cases; style matters less than clarity.",
            tags=("coding",),
        ),
        InterviewStyle(
            key="case_study",
            name={"vi": "Tình huống thực tế", "en": "Case study"},
            description={
                "vi": "Ít câu, mỗi câu là một tình huống dự án để cùng giải quyết.",
                "en": "A few realistic project scenarios solved together.",
            },
            max_follow_ups=3,
            count_multiplier=0.5,
            favour_types=("system_design", "problem_solving", "situational", "business_email"),
            expected_answer="long",
            decision_prompt="Act as a collaborator: add new constraints or information as the "
            "candidate progresses, as in a real project discussion.",
            question_prompt="Each question is a realistic scenario with context and a goal.",
        ),
    ]
}


def get_style(key: str) -> InterviewStyle:
    try:
        return STYLES[key]
    except KeyError as exc:
        raise Unprocessable(
            f"Unknown interview style '{key}'. Available: {', '.join(STYLES)}"
        ) from exc


def question_mix(
    base: dict[str, float],
    persona_bias: dict[str, float],
    style: InterviewStyle,
    allowed: list[str] | None = None,
) -> dict[str, float]:
    """Domain mix × persona bias × style preference → normalised shares. A style may pull
    in a pack type missing from the default mix (e.g. live_coding → coding)."""
    mix = {t: share * persona_bias.get(t, 1.0) for t, share in base.items()}
    for t in style.favour_types:
        if allowed and t in allowed and t not in mix:
            mix[t] = 0.15
    favoured = [t for t in style.favour_types if t in mix]
    if favoured:
        mix = {t: (s * 3 if t in favoured else s * 0.3) for t, s in mix.items()}
    total = sum(mix.values()) or 1.0
    return {t: round(s / total, 3) for t, s in sorted(mix.items(), key=lambda x: -x[1])}


def question_count(requested: int, style: InterviewStyle) -> int:
    return max(3, min(20, round(requested * style.count_multiplier)))
