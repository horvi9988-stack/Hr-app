import json
import logging

from app.ai.factory import get_ai_provider
from app.ai.prompts import CV_PARSER_SYSTEM

logger = logging.getLogger("ai.cv_parser")


async def parse_cv(raw_text: str) -> dict:
    """Parse CV raw text into structured data using AI.

    Returns dict with keys: skills, experience, education, keywords, summary, years_of_experience
    """
    if not raw_text or len(raw_text.strip()) < 20:
        logger.warning("CV text too short to parse: %d chars", len(raw_text or ""))
        return {
            "skills": [],
            "experience": [],
            "education": [],
            "keywords": [],
            "summary": "No CV data provided",
            "years_of_experience": 0,
        }

    provider = get_ai_provider()

    logger.info("Parsing CV: %d characters", len(raw_text))

    result = await provider.structured_output(
        messages=[
            {"role": "system", "content": CV_PARSER_SYSTEM},
            {"role": "user", "content": raw_text},
        ],
        temperature=0.3,
        max_tokens=2000,
    )

    logger.info(
        "CV parsed: %d skills, %d experience entries, summary: %s",
        len(result.get("skills", [])),
        len(result.get("experience", [])),
        result.get("summary", "")[:80],
    )

    return result
