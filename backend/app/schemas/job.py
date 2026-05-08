from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(..., min_length=10)
    requirements: str = ""
    seniority_level: str = Field(default="mid", pattern="^(junior|mid|senior|lead)$")
    salary_min: int | None = None
    salary_max: int | None = None


class JobUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    requirements: str | None = None
    seniority_level: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    ai_improved_description: str | None = None
    screening_questions: str | None = None
    ideal_candidate_profile: str | None = None
    status: str | None = None


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    requirements: str
    seniority_level: str
    salary_min: int | None = None
    salary_max: int | None = None
    ai_improved_description: str | None = None
    screening_questions: str | None = None
    ideal_candidate_profile: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime
    application_count: int = 0


class JobStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(draft|active|closed)$")
