from decimal import Decimal

from app.models.company_dna import (
    CompanyCertification,
    CompanyFinancial,
    CompanyProfile,
    CompanyProject,
    CompanyService,
    EvidenceStatus,
)
from app.schemas.company_dna import CompanyDnaSummary


def compute_company_dna_summary(
    *,
    profile: CompanyProfile | None,
    services: list[CompanyService],
    financials: list[CompanyFinancial],
    projects: list[CompanyProject],
    certifications: list[CompanyCertification],
) -> CompanyDnaSummary:
    score = 0
    if profile is not None:
        if profile.registered_name:
            score += 5
        if profile.gstin:
            score += 5
        if profile.pan:
            score += 5
        if profile.incorporation_year is not None:
            score += 5
        if profile.employee_strength is not None:
            score += 5

    if len(services) >= 1:
        score += 20

    if len(financials) >= 3:
        score += 25
    elif len(financials) >= 1:
        score += 15

    if len(projects) >= 1:
        score += 15

    if len(certifications) >= 1:
        score += 15

    sorted_financials = sorted(financials, key=lambda f: f.financial_year, reverse=True)[:3]
    avg_turnover: Decimal | None = None
    if sorted_financials:
        total = sum((f.annual_turnover_inr for f in sorted_financials), Decimal("0.00"))
        avg_turnover = (total / Decimal(len(sorted_financials))).quantize(Decimal("0.01"))

    all_items = [*services, *financials, *projects, *certifications]
    verified_count = sum(1 for item in all_items if item.evidence_status == EvidenceStatus.VERIFIED.value)
    self_declared_count = len(all_items) - verified_count

    return CompanyDnaSummary(
        completeness_percent=min(score, 100),
        average_annual_turnover_inr=avg_turnover,
        turnover_years_count=len(financials),
        verified_items_count=verified_count,
        self_declared_items_count=self_declared_count,
    )
