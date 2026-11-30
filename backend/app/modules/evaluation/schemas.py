from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class QuestionScore(BaseModel):
    score: int = Field(ge=1, le=5)
    evidence: str = Field(description="Quote or paraphrase from the answer justifying the score")
    strengths: list[str] = []
    improvements: list[str] = []
    better_answer: str = Field("", description="A concise model answer for this level")
    # Filled for language-centric domains (comtor): grammar, vocabulary, register…
    language_notes: list[str] = []


class FeedbackSummary(BaseModel):
    headline: str
    strengths: list[str]
    improvements: list[str]
    next_steps: list[str]
    hiring_signal: str = Field(description="strong_no|no|lean_no|lean_yes|yes|strong_yes")


class EvaluationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    interview_id: str
    status: str
    overall_score: int | None
    competency_scores: dict
    question_scores: list
    communication: dict
    feedback: dict
    rubric_version: str | None
    error: str | None
    created_at: datetime
