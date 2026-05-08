import json
import logging

from openai import AsyncOpenAI

from app.ai.base import AIProvider
from app.config import settings

logger = logging.getLogger("ai.openai")


class OpenAIProvider(AIProvider):
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
        )
        self.model = settings.AI_MODEL

    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: dict | None = None,
    ) -> str:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        logger.info(
            "AI request: model=%s, messages=%d, temp=%.1f",
            self.model,
            len(messages),
            temperature,
        )

        response = await self.client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content
        tokens = response.usage.total_tokens if response.usage else 0

        logger.info("AI response: %d chars, tokens=%d", len(content), tokens)
        return content

    async def structured_output(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> dict:
        """Request JSON response and parse it. Retry once on parse failure."""
        for attempt in range(2):
            raw = await self.chat_completion(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
            try:
                return json.loads(raw)
            except json.JSONDecodeError as e:
                logger.warning(
                    "JSON parse attempt %d failed: %s", attempt + 1, str(e)
                )
                if attempt == 0:
                    messages = messages + [
                        {"role": "assistant", "content": raw},
                        {
                            "role": "user",
                            "content": f"Your response was not valid JSON. Error: {e}. Please respond with valid JSON only.",
                        },
                    ]
                else:
                    raise ValueError(f"Failed to get valid JSON after 2 attempts: {e}")
        return {}
