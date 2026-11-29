import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.models.vault import CredentialCategory


class CredentialVersionResponse(BaseModel):
    id: uuid.UUID
    version_number: int
    original_filename: str
    file_hash: str
    file_size_bytes: int
    content_type: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CredentialResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    category: CredentialCategory | str
    issuer: str | None
    reference_number: str | None
    issued_date: date | None
    expiry_date: date | None
    mapped_requirement_id: uuid.UUID | None
    notes: str | None
    current_version: int
    is_expired: bool = False
    is_expiring_soon: bool = False
    versions: list[CredentialVersionResponse] = []
    created_at: datetime
    updated_at: datetime
