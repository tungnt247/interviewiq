"""All ORM tables in one place so Alembic sees a single metadata.

Ownership: each module (documents, question_bank, interviews, evaluation, learning)
reads/writes only its own tables through its repository; cross-module access goes
through the owning module's service. That keeps the door open to splitting a module
into its own service + database later without touching the others.
"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, JSONType, TimestampMixin


class User(IdMixin, TimestampMixin, Base):
    """Local projection of the IdP user (id == JWT `sub`)."""

    __tablename__ = "users"

    email: Mapped[str | None] = mapped_column(String(320), unique=True, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="vi")


# --------------------------------------------------------------------------- documents
class Document(IdMixin, TimestampMixin, Base):
    """An uploaded CV or JD. Raw file lives in blob storage; we keep text + parsed profile."""

    __tablename__ = "documents"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(8))  # cv | jd
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    storage_key: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(Integer)
    # uploaded | parsing | parsed | failed
    status: Mapped[str] = mapped_column(String(16), default="uploaded")
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    # CandidateProfile | JobProfile
    profile: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("ix_documents_user_kind", "user_id", "kind"),)


# ------------------------------------------------------------------------ question bank
class QuestionSet(IdMixin, TimestampMixin, Base):
    """CV × JD × domain × language → a tailored, ordered set of interview questions."""

    __tablename__ = "question_sets"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    cv_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    jd_id: Mapped[str | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    domain: Mapped[str] = mapped_column(String(32))  # it | comtor | …
    language: Mapped[str] = mapped_column(String(8))  # interview language
    secondary_language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    target_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    persona: Mapped[str] = mapped_column(String(32), default="backend_architect")
    style: Mapped[str] = mapped_column(String(32), default="standard")
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|ready|failed
    match_analysis: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    questions: Mapped[list["Question"]] = relationship(
        back_populates="question_set",
        order_by="Question.position",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class Question(IdMixin, Base):
    __tablename__ = "questions"

    question_set_id: Mapped[str] = mapped_column(
        ForeignKey("question_sets.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(32))  # domain-pack question type
    competency: Mapped[str] = mapped_column(String(64))  # domain-pack competency key
    difficulty: Mapped[int] = mapped_column(Integer)  # 1..5
    text: Mapped[str] = mapped_column(Text)
    expected_points: Mapped[list] = mapped_column(JSONType, default=list)
    follow_ups: Mapped[list] = mapped_column(JSONType, default=list)
    # e.g. source passage + language pair for interpretation tasks
    extra: Mapped[dict] = mapped_column(JSONType, default=dict)

    question_set: Mapped[QuestionSet] = relationship(back_populates="questions")


# --------------------------------------------------------------------------- interviews
class Interview(IdMixin, TimestampMixin, Base):
    """One mock-interview session. Replaces the scaffold's single `interviews` blob row:
    transcript moved to `interview_turns`, results to `evaluations` / `learning_plans`."""

    __tablename__ = "interviews"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    question_set_id: Mapped[str] = mapped_column(ForeignKey("question_sets.id"))
    domain: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(8))
    secondary_language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    mode: Mapped[str] = mapped_column(String(8), default="video")  # video|voice|text
    persona: Mapped[str] = mapped_column(String(32), default="backend_architect")
    style: Mapped[str] = mapped_column(String(32), default="standard")
    # Snapshots: what was actually used in this session (presets may change later).
    interviewer_appearance: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    candidate_appearance: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    # Panel interview: persona keys (first = lead). None = single interviewer (`persona`).
    panel: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    onsite_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    onsite_round: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # On-device delivery analytics (aggregates only — no frames/audio leave the device).
    delivery_metrics: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="created")
    # created → live → completed → evaluating → evaluated | failed | abandoned
    room_name: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    recording_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tokens_used: Mapped[int] = mapped_column(Integer, default=0)
    overall_score: Mapped[int | None] = mapped_column(Integer, nullable=True)  # denormalised

    __table_args__ = (Index("ix_interviews_user_created", "user_id", "created_at"),)


class InterviewTurn(IdMixin, Base):
    """Append-only transcript. Written turn-by-turn so a crashed pod loses nothing."""

    __tablename__ = "interview_turns"

    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))  # interviewer | candidate
    question_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    is_follow_up: Mapped[bool] = mapped_column(default=False)
    content: Mapped[str] = mapped_column(Text)
    speaker: Mapped[str | None] = mapped_column(String(32), nullable=True)  # panel persona
    language: Mapped[str] = mapped_column(String(8))
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    # Idempotency: retries / duplicate agent events can't create a second row.
    __table_args__ = (UniqueConstraint("interview_id", "seq", name="uq_turn_seq"),)


# --------------------------------------------------------------------------- evaluation
class Evaluation(IdMixin, TimestampMixin, Base):
    __tablename__ = "evaluations"

    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(16), default="pending")
    overall_score: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 0..100
    competency_scores: Mapped[dict] = mapped_column(JSONType, default=dict)
    question_scores: Mapped[list] = mapped_column(JSONType, default=list)
    communication: Mapped[dict] = mapped_column(JSONType, default=dict)
    feedback: Mapped[dict] = mapped_column(JSONType, default=dict)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rubric_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Set once mastery/reviews/stories/onsite have consumed this evaluation (idempotency
    # guard: a retried post-evaluation job must not count the same answers twice).
    post_processed: Mapped[bool] = mapped_column(default=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


# ----------------------------------------------------------------------------- learning
class LearningPlan(IdMixin, TimestampMixin, Base):
    __tablename__ = "learning_plans"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(16), default="pending")
    gaps: Mapped[list] = mapped_column(JSONType, default=list)
    plan: Mapped[dict] = mapped_column(JSONType, default=dict)
    # {"<week>:<task>": {"verified": true, "score": 0.8, "at": iso}} — set by tutor quizzes
    progress: Mapped[dict] = mapped_column(JSONType, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class LearningResource(IdMixin, Base):
    """Curated catalog (seeded + admin-managed). Plans link to it instead of letting the
    LLM invent URLs. Add a pgvector `embedding` column for semantic matching at scale."""

    __tablename__ = "learning_resources"

    domain: Mapped[str] = mapped_column(String(32), index=True)
    competency: Mapped[str] = mapped_column(String(64), index=True)
    language: Mapped[str] = mapped_column(String(8))
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    kind: Mapped[str] = mapped_column(String(16))  # article|course|book|video|practice
    level: Mapped[int] = mapped_column(Integer, default=2)  # 1..5
    est_hours: Mapped[float] = mapped_column(Float, default=1.0)
    tags: Mapped[list] = mapped_column(JSONType, default=list)


# --------------------------------------------------------------------------- appearance
class AppearancePreset(IdMixin, TimestampMixin, Base):
    """Saved looks: interviewer avatars (optionally per expert) and candidate setups."""

    __tablename__ = "appearance_presets"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    target: Mapped[str] = mapped_column(String(16))  # interviewer | candidate
    name: Mapped[str] = mapped_column(String(60))
    persona: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_default: Mapped[bool] = mapped_column(default=False)
    config: Mapped[dict] = mapped_column(JSONType)

    __table_args__ = (Index("ix_presets_user_target", "user_id", "target"),)


class BackgroundImage(IdMixin, TimestampMixin, Base):
    """User-uploaded virtual background (re-encoded, metadata stripped)."""

    __tablename__ = "background_images"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    storage_key: Mapped[str] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(50))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)


# ============================================================================ v0.6 AI features
class QuestionRetake(IdMixin, TimestampMixin, Base):
    """Re-answer one question from a finished interview; scored with the same rubric."""

    __tablename__ = "question_retakes"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(String(36))
    answer: Mapped[str] = mapped_column(Text)
    previous_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[int] = mapped_column(Integer)
    result: Mapped[dict] = mapped_column(JSONType, default=dict)


class SkillState(IdMixin, Base):
    """Per-user competency mastery (Kalman-style estimate over every scored answer)."""

    __tablename__ = "skill_states"

    user_id: Mapped[str] = mapped_column(String(36))
    domain: Mapped[str] = mapped_column(String(32))
    competency: Mapped[str] = mapped_column(String(64))
    mastery: Mapped[float] = mapped_column(Float, default=2.5)  # 1..5
    uncertainty: Mapped[float] = mapped_column(Float, default=1.5)  # std-dev
    observations: Mapped[int] = mapped_column(Integer, default=0)
    history: Mapped[list] = mapped_column(JSONType, default=list)  # last N mastery values
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("user_id", "domain", "competency", name="uq_skill"),)


class ReviewItem(IdMixin, TimestampMixin, Base):
    """Spaced-repetition card (SM-2) for a question the user answered poorly."""

    __tablename__ = "review_items"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    domain: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(8))
    competency: Mapped[str] = mapped_column(String(64))
    question: Mapped[dict] = mapped_column(JSONType)  # text, type, difficulty, expected_points
    source_question_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    ease: Mapped[float] = mapped_column(Float, default=2.5)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    repetitions: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_score: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (UniqueConstraint("user_id", "source_question_id", name="uq_review_src"),)


class Drill(IdMixin, TimestampMixin, Base):
    """The daily 10-minute drill: due reviews + new questions on the weakest competency."""

    __tablename__ = "drills"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    day: Mapped[str] = mapped_column(String(10))  # YYYY-MM-DD in the user's timezone
    domain: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(8))
    items: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | done

    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_drill_day"),)


class TaskCheck(IdMixin, TimestampMixin, Base):
    """Tutor quiz that must be passed before a learning-plan task counts as done."""

    __tablename__ = "task_checks"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    interview_id: Mapped[str] = mapped_column(String(36), index=True)
    task_key: Mapped[str] = mapped_column(String(16))
    quiz: Mapped[list] = mapped_column(JSONType)
    answers: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    grading: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|passed|failed


class Story(IdMixin, TimestampMixin, Base):
    """STAR story extracted from the user's own answers (or written by them)."""

    __tablename__ = "stories"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    title: Mapped[str] = mapped_column(String(200))
    situation: Mapped[str] = mapped_column(Text, default="")
    task: Mapped[str] = mapped_column(Text, default="")
    action: Mapped[str] = mapped_column(Text, default="")
    result: Mapped[str] = mapped_column(Text, default="")
    competencies: Mapped[list] = mapped_column(JSONType, default=list)
    source_interview_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    source_question_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="vi")

    __table_args__ = (UniqueConstraint("user_id", "source_question_id", name="uq_story_src"),)


class OnsiteLoop(IdMixin, TimestampMixin, Base):
    """Mock onsite: several rounds (HR → tech → client …) and a hiring-committee report."""

    __tablename__ = "onsite_loops"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    cv_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    jd_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    domain: Mapped[str] = mapped_column(String(32))
    language: Mapped[str] = mapped_column(String(8))
    secondary_language: Mapped[str | None] = mapped_column(String(8), nullable=True)
    blueprint: Mapped[dict] = mapped_column(JSONType, default=dict)
    rounds: Mapped[list] = mapped_column(JSONType, default=list)
    status: Mapped[str] = mapped_column(String(16), default="planning")
    # planning → ready → in_progress → reporting → done | failed
    report: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class CodeSubmission(IdMixin, TimestampMixin, Base):
    __tablename__ = "code_submissions"

    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(String(36))
    language: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(Text)
    run_result: Mapped[dict | None] = mapped_column(JSONType, nullable=True)  # from client
    whiteboard_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    review: Mapped[dict] = mapped_column(JSONType, default=dict)


class Glossary(IdMixin, TimestampMixin, Base):
    __tablename__ = "glossaries"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    source_language: Mapped[str] = mapped_column(String(8))
    target_language: Mapped[str] = mapped_column(String(8))
    title: Mapped[str] = mapped_column(String(200))
    jd_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    terms: Mapped[list] = mapped_column(JSONType, default=list)


class InterpretationSession(IdMixin, TimestampMixin, Base):
    __tablename__ = "interpretation_sessions"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    source_language: Mapped[str] = mapped_column(String(8))
    target_language: Mapped[str] = mapped_column(String(8))
    level: Mapped[str] = mapped_column(String(16))
    topic: Mapped[str] = mapped_column(String(200))
    glossary_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    items: Mapped[list] = mapped_column(JSONType, default=list)  # passages + attempts


class CvReview(IdMixin, TimestampMixin, Base):
    __tablename__ = "cv_reviews"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    cv_id: Mapped[str] = mapped_column(String(36))
    jd_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    interview_ids: Mapped[list] = mapped_column(JSONType, default=list)
    suggestions: Mapped[list] = mapped_column(JSONType, default=list)
    dropped_ungrounded: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")


class SelfIntro(IdMixin, TimestampMixin, Base):
    __tablename__ = "self_intros"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    language: Mapped[str] = mapped_column(String(8))
    duration_s: Mapped[int] = mapped_column(Integer)
    register: Mapped[str] = mapped_column(String(16))
    script: Mapped[dict] = mapped_column(JSONType)  # text, key_points, reading, phrases
    attempts: Mapped[list] = mapped_column(JSONType, default=list)


class Organization(IdMixin, TimestampMixin, Base):
    """B2B: a school / training centre / company team."""

    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16), default="school")  # school|center|company
    join_code: Mapped[str] = mapped_column(String(16), unique=True)
    created_by: Mapped[str] = mapped_column(String(36))


class OrgMember(IdMixin, TimestampMixin, Base):
    __tablename__ = "org_members"

    org_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(16))  # admin | mentor | learner
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)

    __table_args__ = (UniqueConstraint("org_id", "user_id", name="uq_org_member"),)


class MentorReview(IdMixin, TimestampMixin, Base):
    """Human mentor reviews the AI-flagged 'most worth watching' moments of an interview."""

    __tablename__ = "mentor_reviews"

    org_id: Mapped[str] = mapped_column(String(36), index=True)
    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    learner_id: Mapped[str] = mapped_column(String(36))
    mentor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="open")  # open|in_review|done
    highlights: Mapped[list] = mapped_column(JSONType, default=list)
    comments: Mapped[list] = mapped_column(JSONType, default=list)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class SdlcSession(IdMixin, TimestampMixin, Base):
    """FEAT-001: end-to-end SDLC case simulation (requirements → … → deploy).

    `scenario["hidden"]` (stakeholder facts, test checklist, rubrics) must never be serialized
    to the client before the session is completed — see sdlc.service.session_out()."""

    __tablename__ = "sdlc_sessions"

    user_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(16))
    level: Mapped[str] = mapped_column(String(16))
    language: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | completed
    scenario: Mapped[dict] = mapped_column(JSONType)
    stages: Mapped[list] = mapped_column(JSONType, default=list)
    chat: Mapped[list] = mapped_column(JSONType, default=list)
    discovered: Mapped[list] = mapped_column(JSONType, default=list)
    questions_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    report: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
