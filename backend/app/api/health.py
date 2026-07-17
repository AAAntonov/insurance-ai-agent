from fastapi import APIRouter

from app.startup.validation import HealthDetails, build_health_details

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/details", response_model=HealthDetails)
def health_details() -> HealthDetails:
    return build_health_details()
