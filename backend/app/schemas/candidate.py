from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CandidateCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    email: str = Field(..., min_length=5)
    phone: str | None = None
    cv_text: str | None = None


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    phone: str | None = None
    cv_raw_text: str | None = None
    cv_parsed: str | None = None
    cv_filename: str | None = None
    created_at: datetime


class ApplicationCreate(BaseModel):
    job_id: str
    name: str = Field(..., min_length=2, max_length=200)
    email: str = Field(..., min_length=5)
    phone: str | None = None
    cv_text: str | None = None


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    candidate_id: str
    status: str
    created_at: datetime


class ApplicationDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    candidate_id: str
    status: str
    created_at: datetime
    candidate: CandidateRead | None = None
    interview_token: str | None = None
