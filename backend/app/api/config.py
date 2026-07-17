from fastapi import APIRouter, HTTPException

from app.core.config import get_config
from app.core.config.models import ConfigSummary
from app.core.exceptions import ConfigError

router = APIRouter()


@router.get("/config/summary", response_model=ConfigSummary)
def config_summary() -> ConfigSummary:
    try:
        return get_config().to_summary()
    except ConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
