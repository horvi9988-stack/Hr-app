import json
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.candidate import Candidate
from app.models.application import Application
from app.models.job import Job
from app.schemas.candidate import ApplicationDetail, ApplicationRead, CandidateRead
from app.services.file_service import save_upload
from app.ai.services.cv_parser import parse_cv

logger = logging.getLogger("routers.candidates")
router = APIRouter(prefix="/api/candidates", tags=["candidates"])


@router.post("/apply", response_model=ApplicationDetail, status_code=201)
async def apply_to_job(
    job_id: str = Form(...),
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(None),
    cv_text: str = Form(None),
    cv_file: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db),
):
    """Apply to a job with candidate info and CV (file upload or pasted text)."""
    # Verify job exists and is active
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Check for existing candidate by email
    result = await db.execute(select(Candidate).where(Candidate.email == email))
    candidate = result.scalar_one_or_none()

    cv_raw_text = cv_text or ""
    cv_filename = None

    # Handle file upload
    if cv_file and cv_file.filename:
        file_content = await cv_file.read()
        max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(file_content) > max_size:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Max size: {settings.MAX_UPLOAD_SIZE_MB}MB",
            )
        try:
            saved_path, extracted_text = await save_upload(
                file_content, cv_file.filename
            )
            cv_raw_text = extracted_text
            cv_filename = cv_file.filename
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    if not candidate:
        candidate = Candidate(
            name=name,
            email=email,
            phone=phone,
            cv_raw_text=cv_raw_text,
            cv_filename=cv_filename,
        )
        db.add(candidate)
        await db.flush()
    else:
        # Update existing candidate info
        candidate.name = name
        if phone:
            candidate.phone = phone
        if cv_raw_text:
            candidate.cv_raw_text = cv_raw_text
        if cv_filename:
            candidate.cv_filename = cv_filename

    # Check for duplicate application
    existing = await db.execute(
        select(Application).where(
            Application.job_id == job_id,
            Application.candidate_id == candidate.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="You have already applied for this position",
        )

    # Parse CV with AI
    if cv_raw_text:
        try:
            parsed = await parse_cv(cv_raw_text)
            candidate.cv_parsed = json.dumps(parsed)
            logger.info("CV parsed for candidate %s", candidate.id)
        except Exception as e:
            logger.error("CV parsing failed for %s: %s", candidate.email, str(e))

    # Create application
    application = Application(
        job_id=job_id,
        candidate_id=candidate.id,
        status="applied",
    )
    db.add(application)
    await db.commit()
    await db.refresh(application)
    await db.refresh(candidate)

    logger.info(
        "New application: candidate=%s, job=%s", candidate.email, job.title
    )

    return ApplicationDetail(
        id=application.id,
        job_id=application.job_id,
        candidate_id=application.candidate_id,
        status=application.status,
        created_at=application.created_at,
        candidate=CandidateRead.model_validate(candidate),
    )


@router.get("/{candidate_id}", response_model=CandidateRead)
async def get_candidate(candidate_id: str, db: AsyncSession = Depends(get_db)):
    """Get a candidate by ID."""
    result = await db.execute(
        select(Candidate).where(Candidate.id == candidate_id)
    )
    candidate = result.scalar_one_or_none()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return CandidateRead.model_validate(candidate)
