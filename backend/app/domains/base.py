"""Domain packs: everything that differs between professions lives here, not in code paths.

A new profession (sales, marketing, nursing…) is a new DomainPack registered in
`registry.py` — question generation, interviewing, scoring and learning plans all read
competencies / question types / rubric from the pack and need no change.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Competency:
    key: str
    name: str
    description: str
    weight: float = 1.0


@dataclass(frozen=True)
class QuestionType:
    key: str
    description: str
    # Bilingual task (e.g. interpretation): prompt in one language, answer in another.
    bilingual: bool = False


@dataclass(frozen=True)
class DomainPack:
    key: str
    name: str
    version: str
    competencies: tuple[Competency, ...]
    question_types: tuple[QuestionType, ...]
    interviewer_persona: str
    question_guidelines: str
    # 1..5 level descriptors shared by all competencies; per-competency nuance lives in
    # Competency.description.
    rubric: dict[int, str]
    # Default question mix, as {question_type: share}.
    question_mix: dict[str, float]
    requires_secondary_language: bool = False
    levels: tuple[str, ...] = ("intern", "fresher", "junior", "middle", "senior", "lead")
    extra: dict = field(default_factory=dict)

    def competency(self, key: str) -> Competency | None:
        return next((c for c in self.competencies if c.key == key), None)

    @property
    def competency_keys(self) -> list[str]:
        return [c.key for c in self.competencies]

    @property
    def question_type_keys(self) -> list[str]:
        return [q.key for q in self.question_types]


DEFAULT_RUBRIC = {
    1: "Không đáp ứng / No relevant answer, major misconceptions.",
    2: "Hạn chế / Partial, superficial, several gaps or errors.",
    3: "Đạt / Correct core answer with minor gaps; meets the level.",
    4: "Tốt / Complete, structured, concrete examples, handles follow-ups.",
    5: "Xuất sắc / Expert depth, trade-offs, beyond the level's expectations.",
}
