from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.admin.backup import BackupCreateResponse, BackupInfo, create_backup, list_backups, restore_backup
from app.auth.dependencies import require_role
from app.auth.models import UserRole
from app.auth.schemas import User

router = APIRouter(prefix="/admin")
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]


@router.post("/backup", response_model=BackupCreateResponse)
def admin_create_backup(_: AdminUser) -> BackupCreateResponse:
    return create_backup()


@router.get("/backups", response_model=list[BackupInfo])
def admin_list_backups(_: AdminUser) -> list[BackupInfo]:
    return list_backups()


@router.post("/backups/{backup_id}/restore")
def admin_restore_backup(backup_id: str, _: AdminUser, confirm: bool = False) -> dict:
    try:
        return restore_backup(backup_id, confirm=confirm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"code": "confirm_required", "message": str(exc)}) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail={"code": "backup_not_found", "message": str(exc)}) from exc
