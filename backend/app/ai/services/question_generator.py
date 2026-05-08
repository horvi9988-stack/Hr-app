import logging

from app.ai.factory import get_ai_provider
from app.ai.prompts import INTERVIEW_QUESTION_GENERATOR_SYSTEM

logger = logging.getLogger("ai.question_generator")


async def generate_interview_questions(
    job_title: str,
    job_description: str,
    job_requirements: str,
    seniority_level: str,
    candidate_cv_summary: str,
) -> list[dict]:
    """Generate tailored interview questions based on job and candidate.

    Returns list of dicts with keys: question, category, purpose
    """
    provider = get_ai_provider()

    user_message = f"""Job Title: {job_title}
Seniority Level: {seniority_level}
Job Description: {job_description}
Requirements: {job_requirements}

Candidate CV Summary:
{candidate_cv_summary}

Generate tailored interview questions for this candidate and role."""

    logger.info("Generating questions for %s - %s level", job_title, seniority_level)

    result = await provider.structured_output(
        messages=[
            {"role": "system", "content": INTERVIEW_QUESTION_GENERATOR_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.7,
        max_tokens=2000,
    )

    questions = result.get("questions", [])
    logger.info("Generated %d interview questions", len(questions))

    return questions
