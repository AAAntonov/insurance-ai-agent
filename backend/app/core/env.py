from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.paths import get_project_root


class EnvSettings(BaseSettings):
    """Переменные окружения. Секреты хранятся только здесь, не в YAML."""

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    router_mock_mode: bool = Field(default=False, alias="ROUTER_MOCK_MODE")
    retrieval_mock_mode: bool = Field(default=False, alias="RETRIEVAL_MOCK_MODE")
    answer_mock_mode: bool = Field(default=False, alias="ANSWER_MOCK_MODE")
    citation_mock_mode: bool = Field(default=False, alias="CITATION_MOCK_MODE")
    quality_mock_mode: bool = Field(default=False, alias="QUALITY_MOCK_MODE")
    knowledge_mock_mode: bool = Field(default=False, alias="KNOWLEDGE_MOCK_MODE")
    demo_mode: bool = Field(default=False, alias="DEMO_MODE")

    model_config = SettingsConfigDict(
        env_file=str(get_project_root() / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    def get_secret(self, env_var_name: str) -> str | None:
        """Получить секрет по имени переменной окружения."""
        import os

        value = os.environ.get(env_var_name, "")
        if value:
            return value
        if env_var_name == "OPENAI_API_KEY" and self.openai_api_key:
            return self.openai_api_key
        if env_var_name == "OPENROUTER_API_KEY" and self.openrouter_api_key:
            return self.openrouter_api_key
        return None

    def is_configured(self, env_var_name: str) -> bool:
        secret = self.get_secret(env_var_name)
        return bool(secret and secret.strip())


_env_settings: EnvSettings | None = None


def get_env_settings() -> EnvSettings:
    global _env_settings
    if _env_settings is None:
        _env_settings = EnvSettings()
    return _env_settings


def reset_env_settings() -> None:
    global _env_settings
    _env_settings = None
