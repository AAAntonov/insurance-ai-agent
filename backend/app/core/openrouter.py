"""OpenRouter — единая точка доступа к LLM (OpenAI-compatible API)."""

from __future__ import annotations

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.core.config import get_config
from app.core.env import get_env_settings

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_APP_NAME = "Insurance AI Agent"
OPENROUTER_SITE_URL = "http://localhost:5173"


def get_openrouter_api_key() -> str | None:
    env = get_env_settings()
    key = env.get_secret("OPENROUTER_API_KEY")
    if key and key.strip():
        return key.strip()
    return None


def resolve_remote_model_id(config_model_id: str) -> str:
    """ID модели для OpenRouter API (может отличаться от ключа в config)."""
    config = get_config()
    model_def = config.models.models.get(config_model_id)
    if model_def and model_def.openrouter_model:
        return model_def.openrouter_model
    return config_model_id


def openrouter_headers() -> dict[str, str]:
    return {
        "HTTP-Referer": OPENROUTER_SITE_URL,
        "X-Title": OPENROUTER_APP_NAME,
    }


def build_chat_model(
    *,
    config_model_id: str,
    api_key: str,
    temperature: float,
    timeout_seconds: int,
    max_tokens: int | None = None,
) -> ChatOpenAI:
    remote_id = resolve_remote_model_id(config_model_id)
    kwargs: dict = {
        "model": remote_id,
        "api_key": api_key,
        "base_url": OPENROUTER_BASE_URL,
        "temperature": temperature,
        "timeout": timeout_seconds,
        "default_headers": openrouter_headers(),
    }
    if max_tokens:
        kwargs["max_tokens"] = max_tokens
    return ChatOpenAI(**kwargs)


def build_embeddings(api_key: str, model: str) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=model,
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
        default_headers=openrouter_headers(),
    )
