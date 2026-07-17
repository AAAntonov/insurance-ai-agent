from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class DocumentRecord(BaseModel):
    id: str
    title: str
    insurance_types: list[str]
    file_path: str
    file_type: str
    version: str = "1.0"
    status: str = "active"
    effective_from: date | None = None
    effective_to: date | None = None
    uploaded_at: str
    updated_at: str
    file_hash: str | None = None
    indexed_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentCreateRequest(BaseModel):
    title: str
    insurance_type: str
    version: str = "1.0"
    effective_from: date | None = None
    effective_to: date | None = None


class DocumentUpdateRequest(BaseModel):
    title: str | None = None
    version: str | None = None
    status: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None


class DocumentPublic(BaseModel):
    id: str
    title: str
    insurance_types: list[str]
    file_path: str
    file_type: str
    version: str
    status: str
    effective_from: date | None
    effective_to: date | None
    uploaded_at: str
    updated_at: str
    indexed_at: str | None
    metadata: dict[str, Any]

    @classmethod
    def from_record(cls, record: DocumentRecord) -> "DocumentPublic":
        return cls(**record.model_dump(mode="json"))
