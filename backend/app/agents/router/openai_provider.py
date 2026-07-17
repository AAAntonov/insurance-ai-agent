import json

from app.agents.router.exceptions import (
    RouterInvalidStructuredResponseError,
    RouterMissingApiKeyError,
    RouterProviderUnavailableError,
    RouterTimeoutError,
)
from app.agents.router.provider_base import RouterLLMProvider
from app.agents.router.schemas import RouterAgentInput, RouterLLMOutput
from app.core.config import get_config
from app.core.env import EnvSettings
from app.core.openrouter import build_chat_model


class OpenAIRouterProvider(RouterLLMProvider):
    async def route(
        self,
        agent_input: RouterAgentInput,
        system_prompt: str,
        *,
        model_id: str,
        temperature: float,
        timeout_seconds: int,
    ) -> RouterLLMOutput:
        config = get_config()
        model_def = config.models.models.get(model_id)
        if not model_def:
            from app.agents.router.exceptions import RouterUnknownModelError

            raise RouterUnknownModelError(f"Неизвестная модель: {model_id}")

        env = EnvSettings()
        api_key = env.get_secret(model_def.api_key_env)
        if not api_key:
            raise RouterMissingApiKeyError(
                f"API-ключ не настроен: {model_def.api_key_env}"
            )

        user_payload = {
            "question": agent_input.question,
            "conversation_context": agent_input.conversation_context,
            "available_insurance_types": agent_input.available_insurance_types,
            "available_methodologist_groups": agent_input.available_methodologist_groups,
        }

        try:
            llm = build_chat_model(
                config_model_id=model_id,
                api_key=api_key,
                temperature=temperature,
                timeout_seconds=timeout_seconds,
                max_tokens=model_def.max_tokens,
            )
            structured = llm.with_structured_output(RouterLLMOutput)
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
            raise RouterTimeoutError("Превышено время ожидания ответа провайдера") from exc
        except Exception as exc:
            msg = str(exc).lower()
            if "timeout" in msg or "timed out" in msg:
                raise RouterTimeoutError("Превышено время ожидания ответа провайдера") from exc
            raise RouterProviderUnavailableError(
                f"Провайдер недоступен: {exc}"
            ) from exc

        if not isinstance(result, RouterLLMOutput):
            try:
                result = RouterLLMOutput.model_validate(result)
            except Exception as exc:
                raise RouterInvalidStructuredResponseError(
                    "Модель вернула невалидный структурированный ответ"
                ) from exc

        return result
