from app.ai.base import AIProvider
from app.config import settings

_provider: AIProvider | None = None


def get_ai_provider() -> AIProvider:
    global _provider
    if _provider is None:
        if settings.AI_PROVIDER == "openai":
            from app.ai.openai_provider import OpenAIProvider

            _provider = OpenAIProvider()
        else:
            raise ValueError(f"Unknown AI provider: {settings.AI_PROVIDER}")
    return _provider
