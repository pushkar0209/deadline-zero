import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, require_org_roles
from app.db.session import get_db_session
from app.models.organization import OrganizationMember, OrganizationRole
from app.models.tender import (
    RequirementCategory,
    TenderDocument,
    TenderDocumentPage,
    TenderRequirement,
)
from app.schemas.tender import (
    TenderDocumentDetailResponse,
    TenderDocumentPageResponse,
    TenderDocumentSummaryResponse,
    TenderRequirementResponse,
    TenderRequirementReviewUpdate,
)
from app.services.audit import record_audit_log
from app.services.tender_extractor import extract_requirements_from_pages
from app.services.tender_processor import process_tender_pdf

router = APIRouter(prefix="/organizations/{org_id}/tenders", tags=["tenders"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)


@router.post("", response_model=TenderDocumentDetailResponse, status_code=status.HTTP_201_CREATED)
async def upload_tender_pdf(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    original_source_url: str | None = Form(default=None),
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    content = await file.read()
    filename = file.filename or "tender.pdf"
    doc_id = uuid.uuid4()

    try:
        processed = process_tender_pdf(
            organization_id=membership.organization_id,
            document_id=doc_id,
            filename=filename,
            content=content,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    extracted_reqs = (
        [] if processed.ocr_required else extract_requirements_from_pages(processed.pages)
    )

    tender_ref = next(
        (r.requirement_text for r in extracted_reqs if r.category == RequirementCategory.TENDER_ID.value),
        None,
    )
    issuing_auth = next(
        (
            r.requirement_text
            for r in extracted_reqs
            if r.category == RequirementCategory.ISSUING_AUTHORITY.value
        ),
        None,
    )

    doc = TenderDocument(
        id=doc_id,
        organization_id=membership.organization_id,
        uploaded_by_user_id=membership.user_id,
        title=title.strip() if title else Path(filename).stem,
        tender_reference=tender_ref[:120] if tender_ref else None,
        issuing_authority=issuing_auth[:240] if issuing_auth else None,
        original_filename=filename,
        storage_path=processed.storage_path,
        file_hash=processed.file_hash,
        file_size_bytes=processed.file_size_bytes,
        page_count=processed.page_count,
        extraction_status=processed.extraction_status,
        ocr_required=processed.ocr_required,
        original_source_url=original_source_url.strip() if original_source_url else None,
    )
    db.add(doc)
    await db.flush()

    page_models = [
        TenderDocumentPage(
            tender_document_id=doc.id,
            page_number=p.page_number,
            text_content=p.text_content,
            char_count=p.char_count,
            is_scanned_candidate=p.is_scanned_candidate,
        )
        for p in processed.pages
    ]
    db.add_all(page_models)

    req_models = [
        TenderRequirement(
            organization_id=membership.organization_id,
            tender_document_id=doc.id,
            category=r.category,
            title=r.title,
            requirement_text=r.requirement_text,
            is_mandatory=r.is_mandatory,
            page_number=r.page_number,
            source_excerpt=r.source_excerpt,
            extraction_confidence=r.extraction_confidence,
        )
        for r in extracted_reqs
    ]
    db.add_all(req_models)

    await record_audit_log(
        db,
        action="tender.uploaded",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="tender_document",
        target_id=str(doc.id),
        details={
            "filename": filename,
            "page_count": doc.page_count,
            "ocr_required": doc.ocr_required,
            "requirements_extracted": len(req_models),
        },
    )

    await db.commit()
    await db.refresh(doc)
    for pm in page_models:
        await db.refresh(pm)
    for rm in req_models:
        await db.refresh(rm)

    return TenderDocumentDetailResponse(
        id=doc.id,
        organization_id=doc.organization_id,
        title=doc.title,
        tender_reference=doc.tender_reference,
        issuing_authority=doc.issuing_authority,
        original_filename=doc.original_filename,
        file_hash=doc.file_hash,
        file_size_bytes=doc.file_size_bytes,
        page_count=doc.page_count,
        extraction_status=doc.extraction_status,
        ocr_required=doc.ocr_required,
        original_source_url=doc.original_source_url,
        requirements_count=len(req_models),
        created_at=doc.created_at,
        pages=[TenderDocumentPageResponse.model_validate(p) for p in page_models],
        requirements=[TenderRequirementResponse.model_validate(r) for r in req_models],
    )


@router.get("", response_model=list[TenderDocumentSummaryResponse])
async def list_tenders(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    req_count_subq = (
        select(
            TenderRequirement.tender_document_id,
            func.count(TenderRequirement.id).label("req_count"),
        )
        .group_by(TenderRequirement.tender_document_id)
        .subquery()
    )

    stmt = (
        select(TenderDocument, func.coalesce(req_count_subq.c.req_count, 0))
        .outerjoin(req_count_subq, req_count_subq.c.tender_document_id == TenderDocument.id)
        .where(TenderDocument.organization_id == membership.organization_id)
        .order_by(TenderDocument.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await db.execute(stmt)).all()
    return [
        TenderDocumentSummaryResponse(
            id=doc.id,
            organization_id=doc.organization_id,
            title=doc.title,
            tender_reference=doc.tender_reference,
            issuing_authority=doc.issuing_authority,
            original_filename=doc.original_filename,
            file_hash=doc.file_hash,
            file_size_bytes=doc.file_size_bytes,
            page_count=doc.page_count,
            extraction_status=doc.extraction_status,
            ocr_required=doc.ocr_required,
            original_source_url=doc.original_source_url,
            requirements_count=req_count,
            created_at=doc.created_at,
        )
        for doc, req_count in rows
    ]


@router.get("/{tender_id}", response_model=TenderDocumentDetailResponse)
async def get_tender_detail(
    tender_id: uuid.UUID,
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    doc = (
        await db.execute(
            select(TenderDocument).where(
                TenderDocument.id == tender_id,
                TenderDocument.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found")

    pages = list(
        (
            await db.execute(
                select(TenderDocumentPage)
                .where(TenderDocumentPage.tender_document_id == doc.id)
                .order_by(TenderDocumentPage.page_number.asc())
            )
        )
        .scalars()
        .all()
    )
    reqs = list(
        (
            await db.execute(
                select(TenderRequirement)
                .where(TenderRequirement.tender_document_id == doc.id)
                .order_by(TenderRequirement.page_number.asc(), TenderRequirement.created_at.asc())
            )
        )
        .scalars()
        .all()
    )

    return TenderDocumentDetailResponse(
        id=doc.id,
        organization_id=doc.organization_id,
        title=doc.title,
        tender_reference=doc.tender_reference,
        issuing_authority=doc.issuing_authority,
        original_filename=doc.original_filename,
        file_hash=doc.file_hash,
        file_size_bytes=doc.file_size_bytes,
        page_count=doc.page_count,
        extraction_status=doc.extraction_status,
        ocr_required=doc.ocr_required,
        original_source_url=doc.original_source_url,
        requirements_count=len(reqs),
        created_at=doc.created_at,
        pages=[TenderDocumentPageResponse.model_validate(p) for p in pages],
        requirements=[TenderRequirementResponse.model_validate(r) for r in reqs],
    )


@router.get("/{tender_id}/download")
async def download_original_tender_pdf(
    tender_id: uuid.UUID,
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    doc = (
        await db.execute(
            select(TenderDocument).where(
                TenderDocument.id == tender_id,
                TenderDocument.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found")

    file_path = Path(doc.storage_path)
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Stored PDF file is missing"
        )

    await record_audit_log(
        db,
        action="tender.downloaded",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="tender_document",
        target_id=str(doc.id),
    )
    await db.commit()

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=doc.original_filename,
    )


@router.patch(
    "/{tender_id}/requirements/{requirement_id}",
    response_model=TenderRequirementResponse,
)
async def update_requirement_review_status(
    tender_id: uuid.UUID,
    requirement_id: uuid.UUID,
    payload: TenderRequirementReviewUpdate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    req = (
        await db.execute(
            select(TenderRequirement).where(
                TenderRequirement.id == requirement_id,
                TenderRequirement.tender_document_id == tender_id,
                TenderRequirement.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if req is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tender requirement not found"
        )

    req.review_status = payload.review_status.value
    await record_audit_log(
        db,
        action="tender.requirement_reviewed",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="tender_requirement",
        target_id=str(req.id),
        details={"review_status": req.review_status},
    )
    await db.commit()
    await db.refresh(req)
    return TenderRequirementResponse.model_validate(req)


@router.delete("/{tender_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tender(
    tender_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    doc = (
        await db.execute(
            select(TenderDocument).where(
                TenderDocument.id == tender_id,
                TenderDocument.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found")
    await record_audit_log(
        db,
        action="tender.deleted",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="tender_document",
        target_id=str(doc.id),
    )
    await db.delete(doc)
    await db.commit()
