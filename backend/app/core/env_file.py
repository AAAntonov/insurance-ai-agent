from __future__ import annotations

import os
import time
from pathlib import Path

from app.core.paths import get_project_root

ALLOWED_ENV_KEYS = frozenset(
    {
        "OPENROUTER_API_KEY",
        "DEMO_MODE",
        "ROUTER_MOCK_MODE",
        "RETRIEVAL_MOCK_MODE",
        "ANSWER_MOCK_MODE",
        "CITATION_MOCK_MODE",
        "QUALITY_MOCK_MODE",
        "KNOWLEDGE_MOCK_MODE",
    }
)


def get_env_path() -> Path:
    return get_project_root() / ".env"


def _parse_env_lines(content: str) -> list[tuple[str | None, str]]:
    """Return list of (key, line) where key is None for comments/blanks."""
    rows: list[tuple[str | None, str]] = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            rows.append((None, line))
            continue
        if "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            rows.append((key, line))
        else:
            rows.append((None, line))
    return rows


def read_env_file() -> dict[str, str]:
    path = get_env_path()
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def update_env_variables(updates: dict[str, str | bool]) -> None:
    path = get_env_path()
    if not path.exists():
        example = get_project_root() / ".env.example"
        if example.exists():
            path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            path.write_text("", encoding="utf-8")

    content = path.read_text(encoding="utf-8")
    rows = _parse_env_lines(content)
    existing_keys = {key for key, _ in rows if key}

    normalized: dict[str, str] = {}
    for key, value in updates.items():
        if key not in ALLOWED_ENV_KEYS:
            raise ValueError(f"Переменная не разрешена: {key}")
        if isinstance(value, bool):
            normalized[key] = "true" if value else "false"
        else:
            normalized[key] = str(value)

    new_lines: list[str] = []
    replaced: set[str] = set()
    for key, line in rows:
        if key and key in normalized:
            new_lines.append(f"{key}={normalized[key]}")
            replaced.add(key)
        else:
            new_lines.append(line)

    for key, value in normalized.items():
        if key not in replaced:
            new_lines.append(f"{key}={value}")

    text = "\n".join(new_lines).rstrip() + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".env.tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        os.replace(str(tmp), str(path))
    except OSError:
        for attempt in range(8):
            try:
                path.write_text(text, encoding="utf-8")
                tmp.unlink(missing_ok=True)
                return
            except OSError:
                time.sleep(0.05 * (attempt + 1))
        path.write_text(text, encoding="utf-8")
        tmp.unlink(missing_ok=True)


def update_default_model(model_id: str) -> None:
    import yaml

    from app.core.config.loader import reset_config_cache
    from app.graph.storage import atomic_write_yaml

    config_path = get_project_root() / "config" / "models.yaml"
    with open(config_path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if model_id not in (data.get("models") or {}):
        raise ValueError(f"Неизвестная модель: {model_id}")
    data["default_model"] = model_id
    atomic_write_yaml(config_path, data)
    reset_config_cache()


def mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "****"
    return f"{value[:4]}...{value[-4:]}"
