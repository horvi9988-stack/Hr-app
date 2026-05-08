import json
import logging

from app.ai.factory import get_ai_provider
from app.ai.prompts import JOB_POST_GENERATOR_SYSTEM

logger = logging.getLogger("ai.job_post_generator")


async def generate_job_post(
    title: str,
    description: str,
    requirements: str,
    seniority_level: str,
    salary_min: int | None = None,
    salary_max: int | None = None,
) -> dict:
    """Generate an improved job posting with screening questions and ideal candidate profile.

    Returns dict with keys: improved_description, screening_questions, ideal_candidate_profile
    """
    provider = get_ai_provider()

    salary_info = ""
    if salary_min or salary_max:
        salary_info = f"\nSalary range: ${salary_min or '?'} - ${salary_max or '?'}"

    user_message = f"""Job Title: {title}
Seniority Level: {seniority_level}
Original Description: {description}
Requirements: {requirements}{salary_info}

Please generate an improved job posting, screening questions, and ideal candidate profile."""

    logger.info("Generating job post for: %s (%s)", title, seniority_level)

    result = await provider.structured_output(
        messages=[
            {"role": "system", "content": JOB_POST_GENERATOR_SYSTEM},
            {"role": "user", "content": user_message},
        ],
        temperature=0.7,
        max_tokens=3000,
    )

    logger.info(
        "Generated job post: %d questions, description length: %d",
        len(result.get("screening_questions", [])),
        len(result.get("improved_description", "")),
    )

    return {
        "improved_description": result.get("improved_description", ""),
        "screening_questions": json.dumps(result.get("screening_questions", [])),
        "ideal_candidate_profile": result.get("ideal_candidate_profile", ""),
    }
