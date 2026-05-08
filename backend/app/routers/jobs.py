import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.job import Job
from app.models.application import Application
from app.schemas.job import JobCreate, JobRead, JobUpdate, JobStatusUpdate
from app.ai.services.job_post_generator import generate_job_post

logger = logging.getLogger("routers.jobs")
router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobRead, status_code=201)
async def create_job(data: JobCreate, db: AsyncSession = Depends(get_db)):
    """Create a new job and optionally generate AI-enhanced posting."""
    job = Job(
        title=data.title,
        description=data.description,
        requirements=data.requirements,
        seniority_level=data.seniority_level,
        salary_min=data.salary_min,
        salary_max=data.salary_max,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Try AI enhancement in background - don't fail job creation if AI fails
    try:
        ai_result = await generate_job_post(
            title=data.title,
            description=data.description,
            requirements=data.requirements,
            seniority_level=data.seniority_level,
            salary_min=data.salary_min,
            salary_max=data.salary_max,
        )
        job.ai_improved_description = ai_result["improved_description"]
        job.screening_questions = ai_result["screening_questions"]
        job.ideal_candidate_profile = ai_result["ideal_candidate_profile"]
        job.status = "active"
        await db.commit()
        await db.refresh(job)
        logger.info("AI-enhanced job posting created: %s", job.id)
    except Exception as e:
        logger.error("AI generation failed for job %s: %s", job.id, str(e))

    result = JobRead.model_validate(job)
    result.application_count = 0
    return result


@router.get("", response_model=list[JobRead])
async def list_jobs(status: str | None = None, db: AsyncSession = Depends(get_db)):
    """List all jobs with application counts."""
    query = select(Job)
    if status:
        query = query.where(Job.status == status)
    query = query.order_by(Job.created_at.desc())

    result = await db.execute(query)
    jobs = result.scalars().all()

    job_reads = []
    for job in jobs:
        jr = JobRead.model_validate(job)
        # Count applications
        count_q = select(func.count()).select_from(Application).where(
            Application.job_id == job.id
        )
        count_result = await db.execute(count_q)
        jr.application_count = count_result.scalar() or 0
        job_reads.append(jr)

    return job_reads


@router.get("/{job_id}", response_model=JobRead)
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single job by ID."""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    jr = JobRead.model_validate(job)
    count_q = select(func.count()).select_from(Application).where(
        Application.job_id == job.id
    )
    count_result = await db.execute(count_q)
    jr.application_count = count_result.scalar() or 0
    return jr


@router.put("/{job_id}", response_model=JobRead)
async def update_job(
    job_id: str, data: JobUpdate, db: AsyncSession = Depends(get_db)
):
    """Update a job."""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(job, key, value)

    await db.commit()
    await db.refresh(job)
    return JobRead.model_validate(job)


@router.patch("/{job_id}/status", response_model=JobRead)
async def update_job_status(
    job_id: str, data: JobStatusUpdate, db: AsyncSession = Depends(get_db)
):
    """Change job status."""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = data.status
    await db.commit()
    await db.refresh(job)
    return JobRead.model_validate(job)
