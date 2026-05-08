from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    application_id: str
    overall_score: int
    communication_score: int
    relevance_score: int
    skills_match_score: int
    experience_score: int
    cultural_fit_score: int
    reasoning: str
    strengths: str | None = None
    concerns: str | None = None
    recommendation: str
    created_at: datetime


class DashboardStats(BaseModel):
    total_jobs: int
    active_jobs: int
    total_candidates: int
    total_interviews: int
    completed_interviews: int
    average_score: float | None = None


class RankedCandidate(BaseModel):
    application_id: str
    candidate_id: str
    candidate_name: str
    candidate_email: str
    status: str
    overall_score: int | None = None
    recommendation: str | None = None
    cv_parsed: str | None = None
    interview_status: str | None = None
    applied_at: datetime


class ApplicationFullDetail(BaseModel):
    application_id: str
    job_title: str
    candidate_name: str
    candidate_email: str
    status: str
    cv_raw_text: str | None = None
    cv_parsed: str | None = None
    evaluation: EvaluationRead | None = None
    interview: list[dict] | None = None
    applied_at: datetime
