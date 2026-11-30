from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MatchAnalysis(BaseModel):
    fit_score: int = Field(ge=0, le=100)
    inferred_level: str
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    focus_competencies: list[str] = Field(
        default_factory=list, description="Competency keys to emphasise in the interview"
    )
    summary: str = ""


class GeneratedQuestion(BaseModel):
    type: str
    competency: str
    difficulty: int = Field(ge=1, le=5)
    text: str = Field(description="Exactly what the interviewer says, in the interview language")
    expected_points: list[str] = Field(
        default_factory=list, description="Key points a strong answer covers"
    )
    follow_ups: list[str] = Field(default_factory=list)
    extra: dict = Field(default_factory=dict)


class GeneratedQuestionSet(BaseModel):
    questions: list[GeneratedQuestion] = Field(min_length=1)


class CreateQuestionSetRequest(BaseModel):
    cv_id: str | None = None
    jd_id: str | None = None
    domain: str = "it"
    language: str = "vi"
    secondary_language: str | None = None
    target_level: str | None = None
    question_count: int = Field(8, ge=3, le=20)
    persona: str | None = Field(
        None,
        description="Interviewer expert key; omitted = "
        "auto-recommended from the JD (GET /meta/interviewers)",
    )
    style: str | None = Field(
        None,
        description="Interview style key; omitted = the expert's default style (GET /meta/styles)",
    )

    @model_validator(mode="after")
    def _need_a_document(self) -> "CreateQuestionSetRequest":
        if not (self.cv_id or self.jd_id):
            raise ValueError("Provide at least one of cv_id / jd_id")
        return self


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    position: int
    type: str
    competency: str
    difficulty: int
    text: str
    expected_points: list[str]
    follow_ups: list[str]
    extra: dict


class QuestionSetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    domain: str
    language: str
    secondary_language: str | None
    target_level: str | None
    persona: str
    style: str
    status: str
    match_analysis: dict | None
    error: str | None
    created_at: datetime
    questions: list[QuestionOut] = []
