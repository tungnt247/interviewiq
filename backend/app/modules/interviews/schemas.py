from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.appearance.schemas import CandidateAppearance, InterviewerAppearance

Mode = Literal["video", "voice", "text"]


class CreateInterviewRequest(BaseModel):
    question_set_id: str
    mode: Mode = "video"
    # Override the question set's interviewer / style for this session (same questions,
    # different expert voice & behaviour — e.g. re-practise the set under pressure).
    persona: str | None = None
    style: str | None = None
    # Panel interview: extra interviewers joining the lead (max 2), e.g. ["hr_talent"].
    panel: list[str] | None = Field(None, max_length=2)
    # Appearance: explicit config > preset id > user's default preset > expert's own look.
    interviewer_appearance: InterviewerAppearance | None = None
    interviewer_preset_id: str | None = None
    candidate_appearance: CandidateAppearance | None = None
    candidate_preset_id: str | None = None


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    question_set_id: str
    domain: str
    language: str
    secondary_language: str | None
    mode: str
    persona: str
    style: str
    interviewer_appearance: dict | None = None
    candidate_appearance: dict | None = None
    panel: list[str] | None = None
    onsite_id: str | None = None
    onsite_round: int | None = None
    delivery_metrics: dict | None = None
    status: str
    overall_score: int | None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime


class TurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    role: str
    question_id: str | None
    is_follow_up: bool
    content: str
    speaker: str | None = None
    language: str
    duration_ms: int | None
    created_at: datetime


class InterviewDetailOut(InterviewOut):
    turns: list[TurnOut] = []


class RealtimeJoinOut(BaseModel):
    url: str
    room: str
    token: str
    identity: str


class CandidateMessage(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    duration_ms: int | None = None


class InterviewerMove(BaseModel):
    """LLM decision after each candidate answer."""

    action: Literal["follow_up", "next", "repeat", "hint"] = Field(
        description="follow_up: probe deeper; next: move on; repeat: candidate asked to "
        "repeat or was off-topic/unclear; hint: candidate is stuck, give a small nudge "
        "(only if hints are allowed)"
    )
    utterance: str = Field(
        "",
        description="For follow_up/repeat: what the interviewer says, in the interview "
        "language. Empty for next.",
    )
    acknowledgement: str = Field(
        "", description="Short neutral acknowledgement before moving on (no evaluation)."
    )
