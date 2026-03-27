"""OpenAI AI assistant service."""

import logging
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)


class AIService:
    """Wraps the OpenAI client and provides chat completion helpers."""

    def __init__(self) -> None:
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not settings.OPENAI_API_KEY:
                raise RuntimeError("OPENAI_API_KEY is not configured")
            from openai import AsyncOpenAI  # lazy import so tests don't require the key
            self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        return self._client

    async def get_response(self, user_message: str, history: list[dict] | None = None) -> str:
        """
        Get a completion from OpenAI given a user message and optional history.

        :param user_message: The latest user message.
        :param history: Optional list of {"role": ..., "content": ...} dicts.
        :returns: The assistant's reply text.
        """
        client = self._get_client()

        messages: list[dict] = [{"role": "system", "content": settings.AI_SYSTEM_PROMPT}]
        if history:
            messages.extend(history[-10:])  # keep last 10 messages for context
        messages.append({"role": "user", "content": user_message})

        try:
            response = await client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                max_tokens=500,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:
            logger.error("OpenAI API error: %s", exc)
            raise

    def is_configured(self) -> bool:
        """Return True if an API key is present."""
        return bool(settings.OPENAI_API_KEY)


ai_service = AIService()
