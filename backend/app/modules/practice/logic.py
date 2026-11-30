"""Pure learning-science logic (no I/O) — easy to unit test and to explain to users.

* Mastery: 1-D Kalman filter per competency. Each scored answer is a noisy observation;
  harder questions are more informative (lower noise). Uncertainty shrinks with evidence,
  and a little process noise lets the estimate move as the person improves.
* Review scheduling: SM-2 (the SuperMemo/Anki algorithm) on the rubric score 1..5.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

OBS_NOISE = 1.0  # std-dev of one rubric score around true mastery (difficulty 3)
PROCESS_NOISE = 0.05  # variance added per observation: skills drift / improve
HISTORY_LEN = 20


@dataclass
class Mastery:
    mean: float = 2.5
    std: float = 1.5
    n: int = 0


def observe(m: Mastery, score: float, difficulty: int = 3) -> Mastery:
    """Update mastery with one score (1..5). Difficulty 5 counts ~2x difficulty 1."""
    weight = 0.5 + difficulty / 5  # 0.7 .. 1.5
    r = (OBS_NOISE / weight) ** 2
    p = m.std**2 + PROCESS_NOISE
    k = p / (p + r)
    mean = m.mean + k * (score - m.mean)
    std = ((1 - k) * p) ** 0.5
    return Mastery(mean=round(max(1.0, min(5.0, mean)), 3), std=round(std, 3), n=m.n + 1)


@dataclass
class Card:
    ease: float = 2.5
    interval_days: int = 0
    repetitions: int = 0


def sm2(card: Card, score: int) -> Card:
    """score: rubric 1..5 → SM-2 quality 0..5 (we map 1→1 … 5→5; ≥3 = recalled)."""
    q = max(0, min(5, score))
    if q < 3:
        return Card(ease=max(1.3, card.ease - 0.2), interval_days=1, repetitions=0)
    reps = card.repetitions + 1
    interval = 1 if reps == 1 else 6 if reps == 2 else round(card.interval_days * card.ease)
    ease = max(1.3, card.ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    return Card(ease=round(ease, 3), interval_days=interval, repetitions=reps)


def next_due(now: datetime, card: Card) -> datetime:
    return now + timedelta(days=card.interval_days)


def streak(done_days: set[str], today: str) -> int:
    """Consecutive days with a finished drill, ending today (or yesterday if today isn't
    done yet — the streak isn't broken until the day is over)."""
    day = datetime.strptime(today, "%Y-%m-%d").date()
    if today not in done_days:
        day -= timedelta(days=1)
    n = 0
    while day.isoformat() in done_days:
        n += 1
        day -= timedelta(days=1)
    return n
