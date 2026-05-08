import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.job import Job
from app.models.candidate import Candidate
from app.models.application import Application
from app.models.interview import InterviewSession, InterviewMessage
from app.models.evaluation import Evaluation
from app.schemas.evaluation import (
    ApplicationFullDetail,
    DashboardStats,
    EvaluationRead,
    RankedCandidate,
)

logger = logging.getLogger("routers.dashboard")
router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
async def get_stats(db: AsyncSession = Depends(get_db)):
    """Get global dashboard statistics."""
    total_jobs = (await db.execute(select(func.count()).select_from(Job))).scalar() or 0
    active_jobs = (
        await db.execute(
            select(func.count()).select_from(Job).where(Job.status == "active")
        )
    ).scalar() or 0
    total_candidates = (
        await db.execute(select(func.count()).select_from(Candidate))
    ).scalar() or 0
    total_interviews = (
        await db.execute(select(func.count()).select_from(InterviewSession))
    ).scalar() or 0
    completed_interviews = (
        await db.execute(
            select(func.count())
            .select_from(InterviewSession)
            .where(InterviewSession.status == "completed")
        )
    ).scalar() or 0
    avg_score = (
        await db.execute(select(func.avg(Evaluation.overall_score)))
    ).scalar()

    return DashboardStats(
        total_jobs=total_jobs,
        active_jobs=active_jobs,
        total_candidates=total_candidates,
        total_interviews=total_interviews,
        completed_interviews=completed_interviews,
        average_score=round(avg_score, 1) if avg_score else None,
    )


@router.get("/jobs/{job_id}/candidates", response_model=list[RankedCandidate])
async def get_ranked_candidates(
    job_id: str,
    min_score: int = Query(0, ge=0, le=100),
    status: str | None = None,
    sort_by: str = Query("score", pattern="^(score|date|name)$"),
    db: AsyncSession = Depends(get_db),
):
    """Get ranked candidates for a specific job."""
    # Verify job exists
    job_result = await db.execute(select(Job).where(Job.id == job_id))
    if not job_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Job not found")

    # Get applications with candidates and evaluations
    query = (
        select(Application)
        .where(Application.job_id == job_id)
    )
    if status:
        query = query.where(Application.status == status)

    result = await db.execute(query)
    applications = result.scalars().all()

    ranked = []
    for app in applications:
        candidate = app.candidate
        evaluation = app.evaluation
        interview = app.interview_session

        # Filter by min score
        score = evaluation.overall_score if evaluation else None
        if min_score > 0 and (score is None or score < min_score):
            continue

        ranked.append(
            RankedCandidate(
                application_id=app.id,
                candidate_id=candidate.id,
                candidate_name=candidate.name,
                candidate_email=candidate.email,
                status=app.status,
                overall_score=score,
                recommendation=evaluation.recommendation if evaluation else None,
                cv_parsed=candidate.cv_parsed,
                interview_status=interview.status if interview else None,
                applied_at=app.created_at,
            )
        )

    # Sort
    if sort_by == "score":
        ranked.sort(key=lambda x: x.overall_score or 0, reverse=True)
    elif sort_by == "date":
        ranked.sort(key=lambda x: x.applied_at, reverse=True)
    elif sort_by == "name":
        ranked.sort(key=lambda x: x.candidate_name)

    return ranked


@router.get("/applications/{application_id}", response_model=ApplicationFullDetail)
async def get_application_detail(
    application_id: str, db: AsyncSession = Depends(get_db)
):
    """Get full detail for a specific application including evaluation and transcript."""
    result = await db.execute(
        select(Application).where(Application.id == application_id)
    )
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    candidate = application.candidate
    job = application.job
    evaluation = application.evaluation
    interview = application.interview_session

    # Get transcript if interview exists
    transcript = None
    if interview:
        msgs_result = await db.execute(
            select(InterviewMessage)
            .where(InterviewMessage.session_id == interview.id)
            .order_by(InterviewMessage.order)
        )
        messages = msgs_result.scalars().all()
        transcript = [
            {"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()}
            for m in messages
        ]

    return ApplicationFullDetail(
        application_id=application.id,
        job_title=job.title,
        candidate_name=candidate.name,
        candidate_email=candidate.email,
        status=application.status,
        cv_raw_text=candidate.cv_raw_text,
        cv_parsed=candidate.cv_parsed,
        evaluation=EvaluationRead.model_validate(evaluation) if evaluation else None,
        interview=transcript,
        applied_at=application.created_at,
    )
