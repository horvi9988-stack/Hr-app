import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.application import Application
from app.models.interview import InterviewMessage, InterviewSession
from app.schemas.interview import (
    InterviewMessageCreate,
    InterviewMessageRead,
    InterviewSessionRead,
    InterviewStartResponse,
    InterviewTranscript,
    InterviewTurnResponse,
)
from app.ai.services.interview_engine import get_interview_response, get_opening_message
from app.ai.services.question_generator import generate_interview_questions
from app.ai.services.candidate_scorer import score_candidate
from app.models.evaluation import Evaluation

logger = logging.getLogger("routers.interview")
router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/start/{application_id}", response_model=InterviewStartResponse, status_code=201)
async def start_interview(application_id: str, db: AsyncSession = Depends(get_db)):
    """Start an AI screening interview for an application."""
    # Load application with relationships
    result = await db.execute(
        select(Application).where(Application.id == application_id)
    )
    application = result.scalar_one_or_none()
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    # Check if interview already exists
    existing = await db.execute(
        select(InterviewSession).where(
            InterviewSession.application_id == application_id
        )
    )
    existing_session = existing.scalar_one_or_none()
    if existing_session:
        # Return existing session with its first message
        messages_result = await db.execute(
            select(InterviewMessage)
            .where(InterviewMessage.session_id == existing_session.id)
            .order_by(InterviewMessage.order)
            .limit(1)
        )
        first_msg = messages_result.scalar_one_or_none()
        return InterviewStartResponse(
            session=InterviewSessionRead.model_validate(existing_session),
            first_message=InterviewMessageRead.model_validate(first_msg) if first_msg else None,
        )

    job = application.job
    candidate = application.candidate

    # Generate tailored questions
    cv_parsed = {}
    if candidate.cv_parsed:
        try:
            cv_parsed = json.loads(candidate.cv_parsed)
        except json.JSONDecodeError:
            pass

    cv_summary = cv_parsed.get("summary", candidate.cv_raw_text or "No CV provided")

    try:
        questions = await generate_interview_questions(
            job_title=job.title,
            job_description=job.ai_improved_description or job.description,
            job_requirements=job.requirements,
            seniority_level=job.seniority_level,
            candidate_cv_summary=cv_summary,
        )
    except Exception as e:
        logger.error("Question generation failed: %s", str(e))
        questions = [
            {"question": "Tell me about your background and experience.", "category": "experience", "purpose": "ice-breaker"},
            {"question": "Why are you interested in this role?", "category": "behavioral", "purpose": "motivation"},
            {"question": "What are your key technical skills?", "category": "technical", "purpose": "skills assessment"},
            {"question": "Describe a challenging project you worked on.", "category": "behavioral", "purpose": "problem solving"},
            {"question": "Where do you see yourself in 3 years?", "category": "behavioral", "purpose": "career goals"},
        ]

    # Create session
    session = InterviewSession(
        application_id=application_id,
        status="in_progress",
        question_plan=json.dumps(questions),
        max_questions=len(questions),
        started_at=datetime.utcnow(),
    )
    db.add(session)
    await db.flush()

    # Generate opening message
    try:
        opening = await get_opening_message(
            job_title=job.title,
            candidate_name=candidate.name,
        )
    except Exception:
        opening = f"Hello {candidate.name}! Welcome to your screening interview for the {job.title} position. I'll be asking you a few questions to learn more about your background and skills. Let's begin!"

    first_message = InterviewMessage(
        session_id=session.id,
        role="ai",
        content=opening,
        order=0,
    )
    db.add(first_message)

    application.status = "interviewing"
    await db.commit()
    await db.refresh(session)
    await db.refresh(first_message)

    logger.info("Interview started: application=%s, questions=%d", application_id, len(questions))

    return InterviewStartResponse(
        session=InterviewSessionRead.model_validate(session),
        first_message=InterviewMessageRead.model_validate(first_message),
    )


@router.post("/message/{session_id}", response_model=InterviewTurnResponse)
async def send_message(
    session_id: str,
    data: InterviewMessageCreate,
    db: AsyncSession = Depends(get_db),
):
    """Send a candidate message and get AI interviewer response."""
    result = await db.execute(
        select(InterviewSession).where(InterviewSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Interview session not found")

    if session.status == "completed":
        raise HTTPException(status_code=400, detail="Interview is already completed")

    application = session.application
    job = application.job
    candidate = application.candidate

    # Get current message count for ordering
    msg_result = await db.execute(
        select(InterviewMessage)
        .where(InterviewMessage.session_id == session_id)
        .order_by(InterviewMessage.order.desc())
        .limit(1)
    )
    last_msg = msg_result.scalar_one_or_none()
    next_order = (last_msg.order + 1) if last_msg else 0

    # Save candidate message
    candidate_msg = InterviewMessage(
        session_id=session_id,
        role="candidate",
        content=data.content,
        order=next_order,
    )
    db.add(candidate_msg)
    await db.flush()

    # Build message history
    all_msgs_result = await db.execute(
        select(InterviewMessage)
        .where(InterviewMessage.session_id == session_id)
        .order_by(InterviewMessage.order)
    )
    all_msgs = all_msgs_result.scalars().all()
    history = [{"role": msg.role, "content": msg.content} for msg in all_msgs]

    # Parse CV and questions
    cv_parsed = {}
    if candidate.cv_parsed:
        try:
            cv_parsed = json.loads(candidate.cv_parsed)
        except json.JSONDecodeError:
            pass

    questions = []
    if session.question_plan:
        try:
            questions = json.loads(session.question_plan)
        except json.JSONDecodeError:
            pass

    session.current_question_index += 1
    is_complete = session.current_question_index >= session.max_questions

    # Get AI response
    try:
        ai_response = await get_interview_response(
            job_title=job.title,
            job_requirements=job.requirements,
            candidate_summary=cv_parsed.get("summary", ""),
            questions_plan=questions,
            message_history=history,
            current_index=session.current_question_index,
            max_questions=session.max_questions,
        )
    except Exception as e:
        logger.error("AI interview response failed: %s", str(e))
        if is_complete:
            ai_response = "Thank you for your time! That concludes our screening interview. We'll review your responses and get back to you soon."
        else:
            ai_response = "That's great, thank you. Could you tell me more about your relevant experience?"

    # Save AI message
    ai_msg = InterviewMessage(
        session_id=session_id,
        role="ai",
        content=ai_response,
        order=next_order + 1,
    )
    db.add(ai_msg)

    if is_complete:
        session.status = "completed"
        session.completed_at = datetime.utcnow()
        application.status = "interviewed"

    await db.commit()
    await db.refresh(ai_msg)
    await db.refresh(session)

    progress = session.current_question_index / session.max_questions
    questions_remaining = max(0, session.max_questions - session.current_question_index)

    return InterviewTurnResponse(
        ai_message=InterviewMessageRead.model_validate(ai_msg),
        is_complete=is_complete,
        progress=min(1.0, progress),
        questions_remaining=questions_remaining,
    )


@router.get("/session/{session_id}", response_model=InterviewTranscript)
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)):
    """Get interview session with full transcript."""
    result = await db.execute(
        select(InterviewSession).where(InterviewSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    msgs_result = await db.execute(
        select(InterviewMessage)
        .where(InterviewMessage.session_id == session_id)
        .order_by(InterviewMessage.order)
    )
    messages = msgs_result.scalars().all()

    return InterviewTranscript(
        session=InterviewSessionRead.model_validate(session),
        messages=[InterviewMessageRead.model_validate(m) for m in messages],
    )


@router.get("/by-token/{token}", response_model=InterviewTranscript)
async def get_session_by_token(token: str, db: AsyncSession = Depends(get_db)):
    """Get interview session by public token (for candidate access)."""
    result = await db.execute(
        select(InterviewSession).where(InterviewSession.token == token)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    msgs_result = await db.execute(
        select(InterviewMessage)
        .where(InterviewMessage.session_id == session.id)
        .order_by(InterviewMessage.order)
    )
    messages = msgs_result.scalars().all()

    return InterviewTranscript(
        session=InterviewSessionRead.model_validate(session),
        messages=[InterviewMessageRead.model_validate(m) for m in messages],
    )


@router.post("/complete/{session_id}", response_model=InterviewSessionRead)
async def complete_interview(session_id: str, db: AsyncSession = Depends(get_db)):
    """Force-complete an interview and trigger AI scoring."""
    result = await db.execute(
        select(InterviewSession).where(InterviewSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.status = "completed"
    session.completed_at = datetime.utcnow()

    application = session.application
    application.status = "interviewed"

    # Trigger scoring
    try:
        job = application.job
        candidate = application.candidate

        cv_parsed = {}
        if candidate.cv_parsed:
            try:
                cv_parsed = json.loads(candidate.cv_parsed)
            except json.JSONDecodeError:
                pass

        msgs_result = await db.execute(
            select(InterviewMessage)
            .where(InterviewMessage.session_id == session_id)
            .order_by(InterviewMessage.order)
        )
        messages = msgs_result.scalars().all()
        transcript = [{"role": m.role, "content": m.content} for m in messages]

        scores = await score_candidate(
            job_title=job.title,
            job_description=job.ai_improved_description or job.description,
            job_requirements=job.requirements,
            seniority_level=job.seniority_level,
            cv_parsed=cv_parsed,
            interview_transcript=transcript,
        )

        evaluation = Evaluation(
            application_id=application.id,
            **scores,
        )
        db.add(evaluation)
        application.status = "evaluated"
        logger.info(
            "Candidate scored: application=%s, score=%d, rec=%s",
            application.id,
            scores["overall_score"],
            scores["recommendation"],
        )
    except Exception as e:
        logger.error("Scoring failed for application %s: %s", application.id, str(e))

    await db.commit()
    await db.refresh(session)
    return InterviewSessionRead.model_validate(session)
