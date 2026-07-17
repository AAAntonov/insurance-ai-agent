from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


def get_project_root() -> Path:
    return PROJECT_ROOT


def get_data_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.data


def get_logs_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.logs


def get_prompts_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.prompts


def get_graphs_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.graphs


def get_config_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.config


def get_documents_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.documents


def get_knowledge_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.knowledge


def get_indexes_dir() -> Path:
    from app.core.config import get_config

    return get_config().paths.indexes
