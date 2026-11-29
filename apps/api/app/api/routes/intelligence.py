import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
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
from app.models.intelligence import CompanyTenderMatch, EligibilityAssessment, EligibilityStatus
from app.models.organization import Organization, OrganizationMember, OrganizationRole
from app.models.tender import TenderDocument, TenderRequirement
from app.schemas.intelligence import (
    BidReadinessReportResponse,
    EligibilityAssessmentResponse,
    EligibilityAssessmentUpdateRequest,
    EvaluateTenderRequest,
    MatchScoreResponse,
)
from app.services.audit import record_audit_log
from app.services.intelligence_engine import (
    DEFAULT_WEIGHTS,
    compute_company_tender_match,
    evaluate_requirement,
)

router = APIRouter(prefix="/organizations/{org_id}/tenders", tags=["intelligence"])

WRITE_ROLES = (
    OrganizationRole.OWNER,
    OrganizationRole.ADMIN,
    OrganizationRole.BD_MANAGER,
    OrganizationRole.TENDER_MANAGER,
)


def _build_report_response(
    tender: TenderDocument,
    match: CompanyTenderMatch,
    assessments: list[EligibilityAssessment],
    req_by_id: dict[uuid.UUID, TenderRequirement],
) -> BidReadinessReportResponse:
    items: list[EligibilityAssessmentResponse] = []
    counts = {s.value: 0 for s in EligibilityStatus}

    for a in assessments:
        req = req_by_id.get(a.tender_requirement_id)
        effective = a.human_status or a.status
        counts[effective] = counts.get(effective, 0) + 1
        items.append(
            EligibilityAssessmentResponse(
                id=a.id,
                tender_document_id=a.tender_document_id,
                tender_requirement_id=a.tender_requirement_id,
                category=req.category if req else None,
                requirement_title=req.title if req else None,
                is_mandatory=req.is_mandatory if req else True,
                status=a.status,
                human_status=a.human_status,
                human_notes=a.human_notes,
                effective_status=effective,
                page_number=a.page_number,
                source_excerpt=a.source_excerpt,
                company_evidence_summary=a.company_evidence_summary,
                calculation_detail=a.calculation_detail,
                explanation=a.explanation,
                corrective_action=a.corrective_action,
                updated_at=a.updated_at,
            )
        )

    return BidReadinessReportResponse(
        tender_id=tender.id,
        tender_title=tender.title,
        tender_reference=tender.tender_reference,
        match=MatchScoreResponse.model_validate(match),
        assessments=items,
        status_counts=counts,
    )


@router.post("/{tender_id}/evaluate", response_model=BidReadinessReportResponse)
async def evaluate_tender_readiness(
    tender_id: uuid.UUID,
    payload: EvaluateTenderRequest | None = None,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    tender = (
        await db.execute(
            select(TenderDocument).where(
                TenderDocument.id == tender_id, TenderDocument.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if tender is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found")

    if tender.ocr_required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tender requires OCR before eligibility assessment can run",
        )

    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one()
    profile = (
        await db.execute(select(CompanyProfile).where(CompanyProfile.organization_id == org_id))
    ).scalar_one_or_none()
    services = list(
        (await db.execute(select(CompanyService).where(CompanyService.organization_id == org_id)))
        .scalars()
        .all()
    )
    financials = list(
        (
            await db.execute(
                select(CompanyFinancial).where(CompanyFinancial.organization_id == org_id)
            )
        )
        .scalars()
        .all()
    )
    projects = list(
        (await db.execute(select(CompanyProject).where(CompanyProject.organization_id == org_id)))
        .scalars()
        .all()
    )
    certifications = list(
        (
            await db.execute(
                select(CompanyCertification).where(CompanyCertification.organization_id == org_id)
            )
        )
        .scalars()
        .all()
    )
    requirements = list(
        (
            await db.execute(
                select(TenderRequirement)
                .where(
                    TenderRequirement.tender_document_id == tender.id,
                    TenderRequirement.organization_id == org_id,
                )
                .order_by(TenderRequirement.page_number.asc(), TenderRequirement.created_at.asc())
            )
        )
        .scalars()
        .all()
    )

    eval_results = [
        evaluate_requirement(
            req,
            profile=profile,
            services=services,
            financials=financials,
            projects=projects,
            certifications=certifications,
        )
        for req in requirements
    ]

    weights = payload.weights.model_dump() if payload and payload.weights else dict(DEFAULT_WEIGHTS)
    match_result = compute_company_tender_match(
        organization=org,
        profile=profile,
        services=services,
        financials=financials,
        projects=projects,
        certifications=certifications,
        tender=tender,
        requirements=requirements,
        assessments=eval_results,
        weights=weights,
    )

    # Replace previous evaluation for idempotency
    await db.execute(
        delete(EligibilityAssessment).where(
            EligibilityAssessment.tender_document_id == tender.id,
            EligibilityAssessment.organization_id == org_id,
        )
    )
    await db.execute(
        delete(CompanyTenderMatch).where(
            CompanyTenderMatch.tender_document_id == tender.id,
            CompanyTenderMatch.organization_id == org_id,
        )
    )
    await db.flush()

    match_row = CompanyTenderMatch(
        organization_id=org_id,
        tender_document_id=tender.id,
        overall_score=match_result.overall_score,
        technical_score=match_result.technical_score,
        experience_score=match_result.experience_score,
        scope_score=match_result.scope_score,
        financial_score=match_result.financial_score,
        geographic_score=match_result.geographic_score,
        weights_json=match_result.weights,
        matching_evidence=match_result.matching_evidence,
        missing_information=match_result.missing_information,
        qualification_gaps=match_result.qualification_gaps,
    )
    db.add(match_row)

    assessment_rows = [
        EligibilityAssessment(
            organization_id=org_id,
            tender_document_id=tender.id,
            tender_requirement_id=r.tender_requirement_id,
            status=r.status,
            page_number=r.page_number,
            source_excerpt=r.source_excerpt,
            company_evidence_summary=r.company_evidence_summary,
            calculation_detail=r.calculation_detail,
            explanation=r.explanation,
            corrective_action=r.corrective_action,
        )
        for r in eval_results
    ]
    db.add_all(assessment_rows)

    await record_audit_log(
        db,
        action="intelligence.tender_evaluated",
        actor_user_id=membership.user_id,
        organization_id=org_id,
        target_type="tender_document",
        target_id=str(tender.id),
        details={
            "overall_score": match_result.overall_score,
            "assessments_count": len(assessment_rows),
        },
    )

    await db.commit()
    await db.refresh(match_row)
    for row in assessment_rows:
        await db.refresh(row)

    req_by_id = {req.id: req for req in requirements}
    return _build_report_response(tender, match_row, assessment_rows, req_by_id)


@router.get("/{tender_id}/report", response_model=BidReadinessReportResponse)
async def get_bid_readiness_report(
    tender_id: uuid.UUID,
    membership: OrganizationMember = Depends(get_current_org_membership),
    db: AsyncSession = Depends(get_db_session),
):
    org_id = membership.organization_id
    tender = (
        await db.execute(
            select(TenderDocument).where(
                TenderDocument.id == tender_id, TenderDocument.organization_id == org_id
            )
        )
    ).scalar_one_or_none()
    if tender is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender document not found")

    match_row = (
        await db.execute(
            select(CompanyTenderMatch).where(
                CompanyTenderMatch.tender_document_id == tender.id,
                CompanyTenderMatch.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if match_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation report found for this tender. Run evaluation first.",
        )

    assessments = list(
        (
            await db.execute(
                select(EligibilityAssessment)
                .where(
                    EligibilityAssessment.tender_document_id == tender.id,
                    EligibilityAssessment.organization_id == org_id,
                )
                .order_by(EligibilityAssessment.page_number.asc())
            )
        )
        .scalars()
        .all()
    )
    requirements = list(
        (
            await db.execute(
                select(TenderRequirement).where(
                    TenderRequirement.tender_document_id == tender.id,
                    TenderRequirement.organization_id == org_id,
                )
            )
        )
        .scalars()
        .all()
    )
    req_by_id = {req.id: req for req in requirements}
    return _build_report_response(tender, match_row, assessments, req_by_id)


@router.patch(
    "/{tender_id}/assessments/{assessment_id}",
    response_model=EligibilityAssessmentResponse,
)
async def review_eligibility_assessment(
    tender_id: uuid.UUID,
    assessment_id: uuid.UUID,
    payload: EligibilityAssessmentUpdateRequest,
    membership: OrganizationMember = Depends(require_org_roles(*WRITE_ROLES)),
    db: AsyncSession = Depends(get_db_session),
):
    assessment = (
        await db.execute(
            select(EligibilityAssessment).where(
                EligibilityAssessment.id == assessment_id,
                EligibilityAssessment.tender_document_id == tender_id,
                EligibilityAssessment.organization_id == membership.organization_id,
            )
        )
    ).scalar_one_or_none()
    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Eligibility assessment not found"
        )

    if payload.human_status is not None:
        assessment.human_status = payload.human_status.value
    if payload.human_notes is not None:
        assessment.human_notes = payload.human_notes.strip() or None

    await record_audit_log(
        db,
        action="intelligence.assessment_reviewed",
        actor_user_id=membership.user_id,
        organization_id=membership.organization_id,
        target_type="eligibility_assessment",
        target_id=str(assessment.id),
        details={"human_status": assessment.human_status},
    )
    await db.commit()
    await db.refresh(assessment)

    req = (
        await db.execute(
            select(TenderRequirement).where(TenderRequirement.id == assessment.tender_requirement_id)
        )
    ).scalar_one_or_none()
    effective = assessment.human_status or assessment.status

    return EligibilityAssessmentResponse(
        id=assessment.id,
        tender_document_id=assessment.tender_document_id,
        tender_requirement_id=assessment.tender_requirement_id,
        category=req.category if req else None,
        requirement_title=req.title if req else None,
        is_mandatory=req.is_mandatory if req else True,
        status=assessment.status,
        human_status=assessment.human_status,
        human_notes=assessment.human_notes,
        effective_status=effective,
        page_number=assessment.page_number,
        source_excerpt=assessment.source_excerpt,
        company_evidence_summary=assessment.company_evidence_summary,
        calculation_detail=assessment.calculation_detail,
        explanation=assessment.explanation,
        corrective_action=assessment.corrective_action,
        updated_at=assessment.updated_at,
    )
