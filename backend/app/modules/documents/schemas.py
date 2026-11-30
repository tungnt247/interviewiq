from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocKind = Literal["cv", "jd"]


class SkillItem(BaseModel):
    name: str
    level: int = Field(3, ge=1, le=5, description="Self-evidenced proficiency 1..5")
    years: float | None = None


class LanguageSkill(BaseModel):
    code: str = Field(description="ISO 639-1, e.g. vi, en, ja")
    level: str = Field(description="Free text or certificate, e.g. 'N2', 'IELTS 7.0', 'native'")


class ProjectItem(BaseModel):
    name: str
    summary: str
    tech: list[str] = []
    role: str | None = None


class CandidateProfile(BaseModel):
    full_name: str | None = None
    headline: str = ""
    years_experience: float = 0
    seniority: str = Field("junior", description="intern|fresher|junior|middle|senior|lead")
    skills: list[SkillItem] = []
    languages: list[LanguageSkill] = []
    projects: list[ProjectItem] = []
    education: list[str] = []
    summary: str = ""


class JobProfile(BaseModel):
    title: str
    company: str | None = None
    seniority: str = "junior"
    domain: str = Field("it", description="Best-matching domain pack key, e.g. it | comtor")
    required_skills: list[str] = []
    nice_to_have: list[str] = []
    responsibilities: list[str] = []
    languages_required: list[LanguageSkill] = []
    years_required: float | None = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: DocKind
    filename: str
    status: str
    size_bytes: int
    detected_language: str | None
    profile: dict | None
    error: str | None
    created_at: datetime
