import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_org_membership, require_org_roles
from app.db.session import get_db_session
from app.models.company_dna import (
    CompanyCertification,
    CompanyFinancial,
    CompanyProfile,
    CompanyProject,
    CompanyService,
)
from app.models.organization import OrganizationMember, OrganizationRole
from app.schemas.company_dna import (
    CompanyCertificationCreate,
    CompanyCertificationResponse,
    CompanyDnaResponse,
    CompanyFinancialCreate,
    CompanyFinancialResponse,
    CompanyProfileResponse,
    CompanyProfileUpsert,
    CompanyProjectCreate,
    CompanyProjectResponse,
    CompanyServiceCreate,
    CompanyServiceResponse,
    EvidenceStatusUpdate,
)
from app.services.audit import record_audit_log
from app.services.company_dna import compute_company_dna_summary

router = APIRouter(prefix="/organizations/{org_id}/company-dna", tags=["company-dna"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)


@router.get("", response_model=CompanyDnaResponse)
async def get_company_dna(
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id

    profile = (
        await db.execute(select(CompanyProfile).where(CompanyProfile.organization_id == org_id))
    ).scalar_one_or_none()
    services = list(
        (
            await db.execute(
                select(CompanyService)
                .where(CompanyService.organization_id == org_id)
                .order_by(CompanyService.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    financials = list(
        (
            await db.execute(
                select(CompanyFinancial)
                .where(CompanyFinancial.organization_id == org_id)
                .order_by(CompanyFinancial.financial_year.desc())
            )
        )
        .scalars()
        .all()
    )
    projects = list(
        (
            await db.execute(
                select(CompanyProject)
                .where(CompanyProject.organization_id == org_id)
                .order_by(CompanyProject.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    certifications = list(
        (
            await db.execute(
                select(CompanyCertification)
                .where(CompanyCertification.organization_id == org_id)
                .order_by(CompanyCertification.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    summary = compute_company_dna_summary(
        profile=profile,
        services=services,
        financials=financials,
        projects=projects,
        certifications=certifications,
    )

    return CompanyDnaResponse(
        profile=CompanyProfileResponse.model_validate(profile) if profile else None,
        services=[CompanyServiceResponse.model_validate(s) for s in services],
        financials=[CompanyFinancialResponse.model_validate(f) for f in financials],
        projects=[CompanyProjectResponse.model_validate(p) for p in projects],
        certifications=[CompanyCertificationResponse.model_validate(c) for c in certifications],
        summary=summary,
    )


@router.put("/profile", response_model=CompanyProfileResponse)
async def upsert_company_profile(
    payload: CompanyProfileUpsert,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    profile = (
        await db.execute(select(CompanyProfile).where(CompanyProfile.organization_id == org_id))
    ).scalar_one_or_none()

    if profile is None:
        profile = CompanyProfile(organization_id=org_id, registered_name=payload.registered_name.strip())
        db.add(profile)
        action = "company_dna.profile_created"
    else:
        profile.registered_name = payload.registered_name.strip()
        action = "company_dna.profile_updated"

    profile.website = payload.website.strip() if payload.website else None
    profile.registration_number = (
        payload.registration_number.strip() if payload.registration_number else None
    )
    profile.gstin = payload.gstin.strip().upper() if payload.gstin else None
    profile.pan = payload.pan.strip().upper() if payload.pan else None
    profile.registered_office = (
        payload.registered_office.strip() if payload.registered_office else None
    )
    profile.incorporation_year = payload.incorporation_year
    profile.employee_strength = payload.employee_strength
    profile.company_size = payload.company_size.strip() if payload.company_size else None

    await db.flush()
    await record_audit_log(
        db,
        action=action,
        actor_user_id=membership.user_id,
        organization_id=org_id,
        target_type="company_profile",
        target_id=str(profile.id),
    )
    await db.commit()
    await db.refresh(profile)
    return CompanyProfileResponse.model_validate(profile)


@router.post("/services", response_model=CompanyServiceResponse, status_code=status.HTTP_201_CREATED)
async def add_company_service(
    payload: CompanyServiceCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    service = CompanyService(
        organization_id=membership.organization_id,
        category=payload.category.strip(),
        description=payload.description.strip() if payload.description else None,
        experience_years=payload.experience_years,
        evidence_status=payload.evidence_status.value,
    )
    db.add(service)
    await db.flush()
    await record_audit_log(
        db,
        action="company_dna.service_added",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="company_service",
        target_id=str(service.id),
        details={"category": service.category},
    )
    await db.commit()
    await db.refresh(service)
    return CompanyServiceResponse.model_validate(service)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company_service(
    service_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    item = (
        await db.execute(
            select(CompanyService).where(
                CompanyService.id == service_id,
                CompanyService.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    await db.delete(item)
    await db.commit()


@router.post(
    "/financials", response_model=CompanyFinancialResponse, status_code=status.HTTP_201_CREATED
)
async def add_company_financial(
    payload: CompanyFinancialCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    fy = payload.financial_year.strip()
    existing = (
        await db.execute(
            select(CompanyFinancial).where(
                CompanyFinancial.organization_id == membership.organization_id,
                CompanyFinancial.financial_year == fy,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Financial record for {fy} already exists",
        )

    record = CompanyFinancial(
        organization_id=membership.organization_id,
        financial_year=fy,
        annual_turnover_inr=payload.annual_turnover_inr,
        net_worth_inr=payload.net_worth_inr,
        audited_statement_available=payload.audited_statement_available,
        evidence_status=payload.evidence_status.value,
    )
    db.add(record)
    await db.flush()
    await record_audit_log(
        db,
        action="company_dna.financial_added",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="company_financial",
        target_id=str(record.id),
        details={"financial_year": fy},
    )
    await db.commit()
    await db.refresh(record)
    return CompanyFinancialResponse.model_validate(record)


@router.delete("/financials/{financial_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company_financial(
    financial_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    item = (
        await db.execute(
            select(CompanyFinancial).where(
                CompanyFinancial.id == financial_id,
                CompanyFinancial.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Financial record not found"
        )
    await db.delete(item)
    await db.commit()


@router.post("/projects", response_model=CompanyProjectResponse, status_code=status.HTTP_201_CREATED)
async def add_company_project(
    payload: CompanyProjectCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    project = CompanyProject(
        organization_id=membership.organization_id,
        title=payload.title.strip(),
        client_name=payload.client_name.strip(),
        client_category=payload.client_category.strip(),
        contract_value_inr=payload.contract_value_inr,
        duration_months=payload.duration_months,
        technologies_used=payload.technologies_used.strip() if payload.technologies_used else None,
        scope_of_work=payload.scope_of_work.strip() if payload.scope_of_work else None,
        completion_status=payload.completion_status.strip(),
        has_work_order=payload.has_work_order,
        has_completion_certificate=payload.has_completion_certificate,
        evidence_status=payload.evidence_status.value,
    )
    db.add(project)
    await db.flush()
    await record_audit_log(
        db,
        action="company_dna.project_added",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="company_project",
        target_id=str(project.id),
        details={"title": project.title},
    )
    await db.commit()
    await db.refresh(project)
    return CompanyProjectResponse.model_validate(project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company_project(
    project_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    item = (
        await db.execute(
            select(CompanyProject).where(
                CompanyProject.id == project_id,
                CompanyProject.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    await db.delete(item)
    await db.commit()


@router.post(
    "/certifications",
    response_model=CompanyCertificationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_company_certification(
    payload: CompanyCertificationCreate,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    cert = CompanyCertification(
        organization_id=membership.organization_id,
        certification_type=payload.certification_type.strip(),
        issuer=payload.issuer.strip() if payload.issuer else None,
        certificate_number=payload.certificate_number.strip() if payload.certificate_number else None,
        issued_date=payload.issued_date,
        expiry_date=payload.expiry_date,
        evidence_status=payload.evidence_status.value,
    )
    db.add(cert)
    await db.flush()
    await record_audit_log(
        db,
        action="company_dna.certification_added",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="company_certification",
        target_id=str(cert.id),
        details={"certification_type": cert.certification_type},
    )
    await db.commit()
    await db.refresh(cert)
    return CompanyCertificationResponse.model_validate(cert)


@router.delete("/certifications/{certification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company_certification(
    certification_id: uuid.UUID,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    item = (
        await db.execute(
            select(CompanyCertification).where(
                CompanyCertification.id == certification_id,
                CompanyCertification.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Certification not found"
        )
    await db.delete(item)
    await db.commit()


@router.patch("/{section}/{item_id}/evidence", response_model=dict)
async def update_evidence_status(
    section: str,
    item_id: uuid.UUID,
    payload: EvidenceStatusUpdate,
    membership: OrganizationMember = Depends(
        require_org_roles(OrganizationRole.OWNER, OrganizationRole.ADMIN)
    ),
    db: AsyncSession = Depends(get_db_session),
):
    model_map = {
        "services": CompanyService,
        "financials": CompanyFinancial,
        "projects": CompanyProject,
        "certifications": CompanyCertification,
    }
    model = model_map.get(section)
    if model is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid DNA section")

    item = (
        await db.execute(
            select(model).where(
                model.id == item_id,
                model.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="DNA record not found")

    item.evidence_status = payload.evidence_status.value
    await record_audit_log(
        db,
        action="company_dna.evidence_status_updated",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type=section,
        target_id=str(item_id),
        details={"evidence_status": payload.evidence_status.value},
    )
    await db.commit()
    return {"id": str(item_id), "section": section, "evidence_status": item.evidence_status}
