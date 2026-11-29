import hashlib
import uuid
from datetime import date, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, require_org_roles
from app.core.config import settings
from app.db.session import get_db_session
from app.models.bids import Notification, NotificationType
from app.models.organization import OrganizationMember, OrganizationRole
from app.models.tender import TenderRequirement
from app.models.vault import Credential, CredentialCategory, CredentialVersion
from app.schemas.vault import CredentialResponse, CredentialVersionResponse
from app.services.audit import record_audit_log

router = APIRouter(prefix="/organizations/{org_id}/credentials", tags=["credential-vault"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx"}


def _save_credential_file(
    org_id: uuid.UUID,
    cred_id: uuid.UUID,
    version_number: int,
    filename: str,
    content: bytes,
) -> tuple[str, str]:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported credential file type '{ext}'",
        )
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(content) > settings.max_tender_pdf_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Credential file exceeds 20 MB limit",
        )

    base_dir = Path(settings.storage_dir).resolve()
    cred_dir = base_dir / str(org_id) / "credentials" / str(cred_id)
    cred_dir.mkdir(parents=True, exist_ok=True)
    target = cred_dir / f"v{version_number}{ext}"
    target.write_bytes(content)
    return str(target), hashlib.sha256(content).hexdigest()


def _to_credential_response(
    cred: Credential, versions: list[CredentialVersion]
) -> CredentialResponse:
    today = date.today()
    is_expired = bool(cred.expiry_date and cred.expiry_date < today)
    is_expiring_soon = bool(
        cred.expiry_date and today <= cred.expiry_date <= today + timedelta(days=30)
    )
    return CredentialResponse(
        id=cred.id,
        organization_id=cred.organization_id,
        title=cred.title,
        category=cred.category,
        issuer=cred.issuer,
        reference_number=cred.reference_number,
        issued_date=cred.issued_date,
        expiry_date=cred.expiry_date,
        mapped_requirement_id=cred.mapped_requirement_id,
        notes=cred.notes,
        current_version=cred.current_version,
        is_expired=is_expired,
        is_expiring_soon=is_expiring_soon,
        versions=[CredentialVersionResponse.model_validate(v) for v in versions],
        created_at=cred.created_at,
        updated_at=cred.updated_at,
    )


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
async def upload_credential(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: CredentialCategory = Form(...),
    issuer: str | None = Form(default=None),
    reference_number: str | None = Form(default=None),
    issued_date: date | None = Form(default=None),
    expiry_date: date | None = Form(default=None),
    mapped_requirement_id: uuid.UUID | None = Form(default=None),
    notes: str | None = Form(default=None),
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    if mapped_requirement_id is not None:
        req = (
            await db.execute(
                select(TenderRequirement).where(
                    TenderRequirement.id == mapped_requirement_id,
                    TenderRequirement.organization_id == membership.organization_id,
                )
            )
        ).scalar_one_or_none()
        if req is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Mapped tender requirement not found"
            )

    content = await file.read()
    filename = file.filename or "credential.pdf"
    cred_id = uuid.uuid4()
    storage_path, file_hash = _save_credential_file(
        membership.organization_id, cred_id, 1, filename, content
    )

    cred = Credential(
        id=cred_id,
        organization_id=membership.organization_id,
        title=title.strip(),
        category=category.value,
        issuer=issuer.strip() if issuer else None,
        reference_number=reference_number.strip() if reference_number else None,
        issued_date=issued_date,
        expiry_date=expiry_date,
        mapped_requirement_id=mapped_requirement_id,
        notes=notes.strip() if notes else None,
        current_version=1,
    )
    db.add(cred)
    await db.flush()

    version = CredentialVersion(
        credential_id=cred.id,
        uploaded_by_user_id=membership.user_id,
        version_number=1,
        original_filename=filename,
        storage_path=storage_path,
        file_hash=file_hash,
        file_size_bytes=len(content),
        content_type=file.content_type or "application/octet-stream",
    )
    db.add(version)

    if expiry_date and expiry_date <= date.today() + timedelta(days=30):
        db.add(
            Notification(
                organization_id=membership.organization_id,
                notification_type=NotificationType.EXPIRING_CREDENTIAL.value,
                title=f"Credential expiring: {cred.title}",
                message=f"{cred.title} has expiry date {expiry_date.isoformat()}.",
                entity_type="credential",
                entity_id=str(cred.id),
            )
        )

    await record_audit_log(
        db,
        action="vault.credential_uploaded",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="credential",
        target_id=str(cred.id),
        details={"category": cred.category, "version": 1},
    )
    await db.commit()
    await db.refresh(cred)
    await db.refresh(version)
    return _to_credential_response(cred, [version])


@router.post(
    "/{credential_id}/versions",
    response_model=CredentialResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_credential_version(
    credential_id: uuid.UUID,
    file: UploadFile = File(...),
    expiry_date: date | None = Form(default=None),
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    cred = (
        await db.execute(
            select(Credential).where(
                Credential.id == credential_id,
                Credential.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")

    content = await file.read()
    filename = file.filename or "credential.pdf"
    next_version = cred.current_version + 1
    storage_path, file_hash = _save_credential_file(
        membership.organization_id, cred.id, next_version, filename, content
    )

    version = CredentialVersion(
        credential_id=cred.id,
        uploaded_by_user_id=membership.user_id,
        version_number=next_version,
        original_filename=filename,
        storage_path=storage_path,
        file_hash=file_hash,
        file_size_bytes=len(content),
        content_type=file.content_type or "application/octet-stream",
    )
    db.add(version)
    cred.current_version = next_version
    if expiry_date is not None:
        cred.expiry_date = expiry_date

    await record_audit_log(
        db,
        action="vault.credential_version_added",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="credential",
        target_id=str(cred.id),
        details={"version": next_version},
    )
    await db.commit()
    await db.refresh(cred)

    versions = list(
        (
            await db.execute(
                select(CredentialVersion)
                .where(CredentialVersion.credential_id == cred.id)
                .order_by(CredentialVersion.version_number.desc())
            )
        )
        .scalars()
        .all()
    )
    return _to_credential_response(cred, versions)


@router.get("", response_model=list[CredentialResponse])
async def list_credentials(
    category: str | None = Query(default=None),
    expiring_within_days: int | None = Query(default=None, ge=1, le=365),
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    stmt = select(Credential).where(Credential.organization_id == membership.organization_id)
    if category:
        stmt = stmt.where(Credential.category == category)
    if expiring_within_days is not None:
        cutoff = date.today() + timedelta(days=expiring_within_days)
        stmt = stmt.where(Credential.expiry_date.is_not(None), Credential.expiry_date <= cutoff)
    stmt = stmt.order_by(Credential.updated_at.desc())
    creds = list((await db.execute(stmt)).scalars().all())

    results: list[CredentialResponse] = []
    for cred in creds:
        versions = list(
            (
                await db.execute(
                    select(CredentialVersion)
                    .where(CredentialVersion.credential_id == cred.id)
                    .order_by(CredentialVersion.version_number.desc())
                )
            )
            .scalars()
            .all()
        )
        results.append(_to_credential_response(cred, versions))
    return results


@router.get("/{credential_id}/download")
async def download_credential(
    credential_id: uuid.UUID,
    version: int | None = Query(default=None, ge=1),
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    cred = (
        await db.execute(
            select(Credential).where(
                Credential.id == credential_id,
                Credential.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")

    target_version = version or cred.current_version
    ver = (
        await db.execute(
            select(CredentialVersion).where(
                CredentialVersion.credential_id == cred.id,
                CredentialVersion.version_number == target_version,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Credential version not found"
        )

    file_path = Path(ver.storage_path)
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Stored credential file missing"
        )

    await record_audit_log(
        db,
        action="vault.credential_downloaded",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="credential",
        target_id=str(cred.id),
        details={"version": ver.version_number},
    )
    await db.commit()

    return FileResponse(path=file_path, media_type=ver.content_type, filename=ver.original_filename)


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credential(
    credential_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    cred = (
        await db.execute(
            select(Credential).where(
                Credential.id == credential_id,
                Credential.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if cred is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Credential not found")
    await record_audit_log(
        db,
        action="vault.credential_deleted",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="credential",
        target_id=str(cred.id),
    )
    await db.delete(cred)
    await db.commit()
