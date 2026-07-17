import json

from app.agents.answer.context_builder import build_user_payload
from app.agents.answer.exceptions import (
    AnswerInvalidStructuredResponseError,
    AnswerMissingApiKeyError,
    AnswerProviderUnavailableError,
    AnswerTimeoutError,
    AnswerUnknownModelError,
)
from app.agents.answer.provider_base import AnswerLLMProvider
from app.agents.answer.schemas import AnswerAgentInput, AnswerLLMOutput
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.openrouter import build_chat_model


class OpenAIAnswerProvider(AnswerLLMProvider):
    async def generate(
        self,
        agent_input: AnswerAgentInput,
        sources_context: str,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> AnswerLLMOutput:
        config = get_config()
        model_def = config.models.models.get(model_id)
        if not model_def:
            raise AnswerUnknownModelError(f"Неизвестная модель: {model_id}")

        env = EnvSettings()
        api_key = env.get_secret(model_def.api_key_env)
        if not api_key:
            raise AnswerMissingApiKeyError(
                f"API-ключ не настроен: {model_def.api_key_env}"
            )

        user_payload = build_user_payload(agent_input, sources_context)

        try:
            llm = build_chat_model(
                config_model_id=model_id,
                api_key=api_key,
                temperature=temperature,
                timeout_seconds=timeout_seconds,
                max_tokens=model_def.max_tokens,
            )
            structured = llm.with_structured_output(AnswerLLMOutput)
            result = await structured.ainvoke(
                [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": json.dumps(user_payload, ensure_ascii=False),
                    },
                ]
            )
        except TimeoutError as exc:
            raise AnswerTimeoutError("Превышено время ожидания ответа провайдера") from exc
        except Exception as exc:
            msg = str(exc).lower()
            if "timeout" in msg or "timed out" in msg:
                raise AnswerTimeoutError("Превышено время ожидания ответа провайдера") from exc
            raise AnswerProviderUnavailableError(
                f"Провайдер недоступен: {exc}"
            ) from exc

        if not isinstance(result, AnswerLLMOutput):
            try:
                result = AnswerLLMOutput.model_validate(result)
            except Exception as exc:
                raise AnswerInvalidStructuredResponseError(
                    "Модель вернула невалидный структурированный ответ"
                ) from exc

        return result
