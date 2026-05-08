from abc import ABC, abstractmethod
from typing import Any


class AIProvider(ABC):
    """Abstract base class for AI providers. Swap implementations to change LLM backend."""

    @abstractmethod
    async def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: dict | None = None,
    ) -> str:
        """Send chat messages, return assistant response text."""
        ...

    @abstractmethod
    async def structured_output(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> dict:
        """Send chat messages expecting JSON response, return parsed dict."""
        ...

    # Voice AI hooks - not implemented in MVP, architecture ready
    async def transcribe(self, audio_bytes: bytes, format: str = "webm") -> str:
        """Future: Transcribe audio to text for voice interviews."""
        raise NotImplementedError("Voice transcription not yet implemented")

    async def text_to_speech(self, text: str, voice: str = "default") -> bytes:
        """Future: Convert text to speech audio."""
        raise NotImplementedError("Text-to-speech not yet implemented")
