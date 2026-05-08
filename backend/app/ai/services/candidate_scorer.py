import json
import logging

from app.ai.factory import get_ai_provider
from app.ai.prompts import CANDIDATE_SCORER_SYSTEM

logger = logging.getLogger("ai.candidate_scorer")


async def score_candidate(
    job_title: str,
    job_description: str,
    job_requirements: str,
    seniority_level: str,
    cv_parsed: dict,
    interview_transcript: list[dict[str, str]],
) -> dict:
    """Score a candidate based on their CV and interview transcript.

    Returns dict with scores, reasoning, strengths, concerns, and recommendation.
    """
    provider = get_ai_provider()

    # Format transcript
    transcript_text = "\n".join(
        f"{'Interviewer' if msg['role'] == 'ai' else 'Candidate'}: {msg['content']}"
        for msg in interview_transcript
    )

    # Format CV data
    cv_summary = json.dumps(cv_parsed, indent=2) if isinstance(cv_parsed, dict) else str(cv_parsed)

    user_message = f"""## Job Information
Title: {job_title}
Seniority: {seniority_level}
Description: {job_description}
Requirements: {job_requirements}

## Candidate CV Data
{cv_summary}

## Interview Transcript
{transcript_text}

Please evaluate this candidate and provide your detailed assessment."""

    logger.info("Scoring candidate for %s position", job_title)

    result = await provider.structured_output(
        messages=[
            {"role": "system", "content": CANDIDATE_SCORER_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.3,
        max_tokens=3000,
    )

    # Ensure all required fields with defaults
    scored = {
        "overall_score": max(0, min(100, result.get("overall_score", 50))),
        "communication_score": max(0, min(100, result.get("communication_score", 50))),
        "relevance_score": max(0, min(100, result.get("relevance_score", 50))),
        "skills_match_score": max(0, min(100, result.get("skills_match_score", 50))),
        "experience_score": max(0, min(100, result.get("experience_score", 50))),
        "cultural_fit_score": max(0, min(100, result.get("cultural_fit_score", 50))),
        "reasoning": result.get("reasoning", "No detailed reasoning provided."),
        "strengths": json.dumps(result.get("strengths", [])),
        "concerns": json.dumps(result.get("concerns", [])),
        "recommendation": result.get("recommendation", "maybe"),
    }

    logger.info(
        "Candidate scored: overall=%d, recommendation=%s",
        scored["overall_score"],
        scored["recommendation"],
    )

    return scored
