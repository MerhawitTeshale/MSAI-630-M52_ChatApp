"""Tests for the AI service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.ai_service import AIService


def test_ai_not_configured_without_key():
    service = AIService()
    with patch("app.config.settings") as mock_settings:
        mock_settings.OPENAI_API_KEY = ""
        assert service.is_configured() is False


def test_ai_configured_with_key(monkeypatch):
    monkeypatch.setattr("app.services.ai_service.settings.OPENAI_API_KEY", "sk-test-key")
    service = AIService()
    assert service.is_configured() is True


@pytest.mark.asyncio
async def test_get_response_calls_openai(monkeypatch):
    """Mock the OpenAI client and verify our service passes the right arguments."""
    monkeypatch.setattr("app.services.ai_service.settings.OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setattr("app.services.ai_service.settings.OPENAI_MODEL", "gpt-3.5-turbo")

    mock_choice = MagicMock()
    mock_choice.message.content = "  Hello! I am the AI assistant.  "

    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_client = AsyncMock()
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    service = AIService()
    service._client = mock_client

    result = await service.get_response("What is machine learning?")
    assert result == "Hello! I am the AI assistant."

    mock_client.chat.completions.create.assert_called_once()
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "gpt-3.5-turbo"
    # System prompt + user message
    messages = call_kwargs["messages"]
    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"] == "What is machine learning?"


@pytest.mark.asyncio
async def test_get_response_with_history(monkeypatch):
    """Verify that history is prepended to the messages list."""
    monkeypatch.setattr("app.services.ai_service.settings.OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setattr("app.services.ai_service.settings.OPENAI_MODEL", "gpt-3.5-turbo")

    mock_choice = MagicMock()
    mock_choice.message.content = "Response"
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_client = AsyncMock()
    mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

    service = AIService()
    service._client = mock_client

    history = [
        {"role": "user", "content": "First message"},
        {"role": "assistant", "content": "First reply"},
    ]
    await service.get_response("Second message", history=history)

    messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    # system + history[0] + history[1] + user
    assert len(messages) == 4
    assert messages[1] == {"role": "user", "content": "First message"}
    assert messages[2] == {"role": "assistant", "content": "First reply"}
    assert messages[3] == {"role": "user", "content": "Second message"}


@pytest.mark.asyncio
async def test_get_response_raises_without_key():
    service = AIService()
    with patch("app.services.ai_service.settings.OPENAI_API_KEY", ""):
        with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
            await service.get_response("test")
