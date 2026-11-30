"""Deterministic (non-LLM) metrics: cheap, reproducible, language-aware."""

import re
from collections.abc import Iterable

from app.domains.base import DomainPack
from app.i18n.languages import Language

_PUNCT = re.compile(r"[\s\W_]+", re.UNICODE)


def count_units(text: str, lang: Language) -> int:
    if lang.speech_unit == "char":
        return len(_PUNCT.sub("", text))
    return len(text.split())


def count_fillers(text: str, lang: Language) -> int:
    """Longest-first and consumed on match, so 'kiểu như' isn't also counted as 'kiểu'
    and 'えーと' isn't also counted as 'えー'."""
    low = text.lower()
    total = 0
    for f in sorted(lang.filler_words, key=len, reverse=True):
        pattern = re.escape(f) if lang.speech_unit == "char" else rf"(?<!\w){re.escape(f)}(?!\w)"
        low, n = re.subn(pattern, "\x00", low)
        total += n
    return total


def communication_metrics(
    candidate_turns: Iterable[tuple[str, int | None]], interviewer_units: int, lang: Language
) -> dict:
    """candidate_turns: (text, duration_ms|None). Pace only when audio durations exist."""
    turns = list(candidate_turns)
    units = [count_units(t, lang) for t, _ in turns]
    fillers = sum(count_fillers(t, lang) for t, _ in turns)
    total = sum(units)
    timed = [(u, d) for u, (_, d) in zip(units, turns, strict=True) if d]
    pace = None
    pace_flag = None
    if timed:
        minutes = sum(d for _, d in timed) / 60_000
        pace = round(sum(u for u, _ in timed) / minutes) if minutes else None
        if pace is not None:
            lo, hi = lang.pace_range
            pace_flag = "slow" if pace < lo else "fast" if pace > hi else "ok"
    return {
        "unit": lang.speech_unit,
        "answers": len(turns),
        "avg_answer_length": round(total / len(turns), 1) if turns else 0,
        "filler_count": fillers,
        "filler_per_100": round(100 * fillers / total, 1) if total else 0,
        "pace_per_min": pace,
        "pace_flag": pace_flag,
        "talk_ratio": round(total / (total + interviewer_units), 2) if total else 0,
    }


def aggregate(pack: DomainPack, scored: list[dict]) -> tuple[dict, int | None]:
    """scored: [{competency, score(1..5), difficulty}] → (competency_scores, overall 0..100).

    Harder questions weigh more; competencies never asked are reported as null and
    excluded from the overall score (instead of silently counting as zero).
    """
    comp: dict[str, dict] = {}
    for c in pack.competencies:
        items = [s for s in scored if s["competency"] == c.key]
        if not items:
            comp[c.key] = {"name": c.name, "score": None, "questions": 0}
            continue
        w = sum(s["difficulty"] for s in items)
        avg = sum(s["score"] * s["difficulty"] for s in items) / w
        comp[c.key] = {"name": c.name, "score": round(avg, 2), "questions": len(items)}

    assessed = [
        (pack.competency(k).weight, v["score"]) for k, v in comp.items() if v["score"] is not None
    ]
    if not assessed:
        return comp, None
    mean = sum(w * s for w, s in assessed) / sum(w for w, _ in assessed)
    return comp, round((mean - 1) / 4 * 100)
