from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Gap(BaseModel):
    competency: str
    name: str
    current: float = Field(description="Demonstrated level 0..5 (0 = not assessed/missing)")
    target: float
    priority: Literal["high", "medium", "low"]
    jd_skills: list[str] = []
    roadmaps: list[str] = Field(default_factory=list, description="roadmap.sh slugs")


class PlanTask(BaseModel):
    title: str
    competency: str
    est_hours: float = Field(gt=0)
    resource_ids: list[str] = Field(
        default_factory=list, description="Ids from the provided catalog only"
    )
    practice: str = Field("", description="Concrete exercise / deliverable")


class PlanWeek(BaseModel):
    week: int = Field(ge=1)
    focus: str
    goals: list[str]
    tasks: list[PlanTask]


class GeneratedPlan(BaseModel):
    summary: str
    weeks: list[PlanWeek] = Field(min_length=1)
    milestone_check: str = Field("", description="How to verify readiness, e.g. re-interview")


class LearningPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    interview_id: str
    status: str
    gaps: list
    plan: dict
    progress: dict = {}
    error: str | None
    created_at: datetime
