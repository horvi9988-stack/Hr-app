import json
import logging

from app.ai.factory import get_ai_provider
from app.ai.prompts import INTERVIEW_CONVERSATION_SYSTEM

logger = logging.getLogger("ai.interview_engine")


async def get_interview_response(
    job_title: str,
    job_requirements: str,
    candidate_summary: str,
    questions_plan: list[dict],
    message_history: list[dict[str, str]],
    current_index: int,
    max_questions: int,
) -> str:
    """Generate the next AI interviewer message based on conversation history.

    Args:
        job_title: The job being interviewed for
        job_requirements: Job requirements text
        candidate_summary: AI-parsed CV summary
        questions_plan: Planned questions with categories
        message_history: List of {"role": "ai"|"candidate", "content": "..."} messages
        current_index: Current question index
        max_questions: Total questions planned

    Returns:
        The AI interviewer's next message
    """
    provider = get_ai_provider()

    questions_text = "\n".join(
        f"{i+1}. [{q.get('category', 'general')}] {q.get('question', q) if isinstance(q, dict) else q}"
        for i, q in enumerate(questions_plan)
    )

    system_prompt = INTERVIEW_CONVERSATION_SYSTEM.format(
        job_title=job_title,
        requirements=job_requirements,
        candidate_summary=candidate_summary,
        questions=questions_text,
        current_index=current_index + 1,
        max_questions=max_questions,
    )

    # Build OpenAI-style message list
    messages = [{"role": "system", "content": system_prompt}]
    for msg in message_history:
        role = "assistant" if msg["role"] == "ai" else "user"
        messages.append({"role": role, "content": msg["content"]})

    logger.info(
        "Interview turn: question %d/%d, history length: %d",
        current_index + 1,
        max_questions,
        len(message_history),
    )

    response = await provider.chat_completion(
        messages=messages,
        temperature=0.6,
        max_tokens=500,
    )

    logger.info("Interview response: %d chars", len(response))
    return response


async def get_opening_message(
    job_title: str,
    candidate_name: str,
) -> str:
    """Generate the opening message for an interview session."""
    provider = get_ai_provider()

    messages = [
        {
            "role": "system",
            "content": "You are a professional AI interviewer. Generate a warm, welcoming opening message for a screening interview. Keep it to 2-3 sentences. Be friendly but professional.",
        },
        {
            "role": "user",
            "content": f"Generate an opening message for a screening interview. The candidate's name is {candidate_name} and they're interviewing for the position of {job_title}.",
        },
    ]

    response = await provider.chat_completion(
        messages=messages,
        temperature=0.7,
        max_tokens=200,
    )

    logger.info("Generated opening message for %s", candidate_name)
    return response
