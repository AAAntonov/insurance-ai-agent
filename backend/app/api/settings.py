from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth.dependencies import require_role
from app.auth.models import UserRole
from app.auth.schemas import User
from app.core.config import get_config
from app.core.config.loader import reset_config_cache
from app.core.env import get_env_settings, reset_env_settings
from app.core.env_file import mask_secret, read_env_file, update_default_model, update_env_variables
from app.retrieval.index.store import index_exists, is_mock_mode, load_manifest

router = APIRouter(prefix="/settings")
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


class LlmSettingsUpdate(BaseModel):
    openrouter_api_key: str | None = Field(default=None, description="Новый ключ; пустая строка — не менять")
    default_model: str | None = None
    demo_mode: bool | None = None
    router_mock_mode: bool | None = None
    retrieval_mock_mode: bool | None = None
    answer_mock_mode: bool | None = None
    citation_mock_mode: bool | None = None
    quality_mock_mode: bool | None = None
    knowledge_mock_mode: bool | None = None


@router.get("/summary")
def settings_summary(_: AdminUser) -> dict:
    config = get_config()
    env = get_env_settings()
    summary = config.to_summary()
    index_status: dict = {"exists": index_exists(), "mock_mode": is_mock_mode()}
    if index_exists():
        try:
            m = load_manifest()
            index_status.update(
                {
                    "chunk_count": m.chunk_count,
                    "document_count": m.document_count,
                    "indexed_at": m.indexed_at,
                }
            )
        except Exception as exc:
            index_status["error"] = str(exc)

    graph_version = None
    try:
        from app.graph.storage import get_active_graph_path, load_yaml_graph

        graph_version = load_yaml_graph(get_active_graph_path()).version
    except Exception:
        pass

    env_file = read_env_file()
    key_configured = bool(env_file.get("OPENROUTER_API_KEY", "").strip()) or env.is_configured(
        "OPENROUTER_API_KEY"
    )

    return {
        "app": summary.app.model_dump(),
        "default_model": summary.default_model,
        "available_models": summary.available_models,
        "demo_mode": env.demo_mode,
        "agents": {
            name: {
                "enabled": cfg.enabled,
                "mock_mode": getattr(env, f"{name}_mock_mode", False) or env.demo_mode,
            }
            for name, cfg in summary.agents.items()
        },
        "paths": summary.paths,
        "graph_version": graph_version,
        "index": index_status,
        "secrets_configured": summary.secrets_configured,
        "llm": {
            "provider": "openrouter",
            "api_key_configured": key_configured,
            "api_key_hint": mask_secret(env_file.get("OPENROUTER_API_KEY", "")) if key_configured else None,
            "real_mode_active": key_configured and not env.demo_mode,
        },
    }


@router.put("/llm")
def update_llm_settings(payload: LlmSettingsUpdate, _: AdminUser) -> dict:
    updates: dict[str, str | bool] = {}
    if payload.openrouter_api_key is not None and payload.openrouter_api_key.strip():
        updates["OPENROUTER_API_KEY"] = payload.openrouter_api_key.strip()
    for field in (
        "demo_mode",
        "router_mock_mode",
        "retrieval_mock_mode",
        "answer_mock_mode",
        "citation_mock_mode",
        "quality_mock_mode",
        "knowledge_mock_mode",
    ):
        value = getattr(payload, field)
        if value is not None:
            env_key = field.upper()
            updates[env_key] = value

    try:
        if updates:
            update_env_variables(updates)
        if payload.default_model:
            config = get_config()
            if payload.default_model != config.models.default_model:
                update_default_model(payload.default_model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_settings", "message": str(exc)}) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail={"code": "env_write_failed", "message": f"Не удалось записать .env: {exc}"},
        ) from exc

    reset_env_settings()
    reset_config_cache()
    return {"message": "Настройки LLM сохранены"}


@router.post("/llm/test")
async def test_llm_connection(_: AdminUser) -> dict:
    reset_env_settings()
    env = get_env_settings()
    if env.demo_mode:
        return {"ok": True, "mode": "mock", "message": "Demo mode активен — внешний API не вызывается"}

    if not env.is_configured("OPENROUTER_API_KEY"):
        raise HTTPException(
            status_code=400,
            detail={"code": "missing_api_key", "message": "API-ключ не задан. Укажите ключ OpenRouter в настройках."},
        )

    try:
        from app.core.openrouter import build_chat_model, resolve_remote_model_id

        config = get_config()
        model_id = config.models.default_model
        model_def = config.models.models[model_id]
        api_key = env.get_secret(model_def.api_key_env)
        llm = build_chat_model(
            config_model_id=model_id,
            api_key=api_key or "",
            temperature=0,
            timeout_seconds=45,
            max_tokens=32,
        )
        response = await llm.ainvoke("Ответь одним словом: ok")
        text = getattr(response, "content", str(response))
        return {
            "ok": True,
            "mode": "real",
            "model": model_id,
            "openrouter_model": resolve_remote_model_id(model_id),
            "response_preview": str(text)[:50],
        }
    except Exception as exc:
        msg = str(exc)
        hint = ""
        lower = msg.lower()
        if "403" in msg or "security policy" in lower or "permission" in lower:
            hint = (
                " OpenRouter отклонил запрос (403). Проверьте ключ на openrouter.ai/keys, "
                "лимиты и баланс; убедитесь, что openrouter.ai доступен из вашей сети."
            )
        elif "402" in msg or "insufficient credits" in lower or "payment" in lower:
            hint = " Недостаточно кредитов на OpenRouter — пополните баланс на openrouter.ai/credits."
        raise HTTPException(
            status_code=502,
            detail={"code": "llm_test_failed", "message": f"Не удалось подключиться к OpenRouter: {msg}.{hint}"},
        ) from exc
