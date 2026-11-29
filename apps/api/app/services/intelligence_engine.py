import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from app.models.company_dna import (
    CompanyCertification,
    CompanyFinancial,
    CompanyProfile,
    CompanyProject,
    CompanyService,
    EvidenceStatus,
)
from app.models.intelligence import EligibilityStatus
from app.models.organization import Organization
from app.models.tender import RequirementCategory, TenderDocument, TenderRequirement

DEFAULT_WEIGHTS: dict[str, float] = {
    "technical": 30.0,
    "experience": 25.0,
    "scope": 20.0,
    "financial": 15.0,
    "geographic": 10.0,
}

_TURNOVER_AMOUNT_RE = re.compile(
    r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lac|crore|crores|cr)?",
    re.IGNORECASE,
)
_YEARS_RE = re.compile(r"(\d+)\s*(?:financial\s*)?years?", re.IGNORECASE)
_PROJECT_COUNT_RE = re.compile(
    r"(?:at\s*least|minimum|min\.?)\s*(\d+)\s+(?:[a-z0-9\-/]+\s+){0,4}?(?:projects?|works?|assignments?)",
    re.IGNORECASE,
)


@dataclass
class RequirementEvaluationResult:
    tender_requirement_id: object
    status: str
    page_number: int
    source_excerpt: str
    company_evidence_summary: str
    calculation_detail: str | None
    explanation: str
    corrective_action: str


@dataclass
class MatchScoreResult:
    overall_score: float
    technical_score: float
    experience_score: float
    scope_score: float
    financial_score: float
    geographic_score: float
    weights: dict[str, float]
    matching_evidence: list[str]
    missing_information: list[str]
    qualification_gaps: list[str]


def _parse_inr_amount(text: str) -> Decimal | None:
    match = _TURNOVER_AMOUNT_RE.search(text)
    if not match:
        return None
    raw_num = match.group(1).replace(",", "")
    try:
        value = Decimal(raw_num)
    except InvalidOperation:
        return None
    unit = (match.group(2) or "").lower()
    if unit in {"lakh", "lakhs", "lac"}:
        return value * Decimal(100000)
    if unit in {"crore", "crores", "cr"}:
        return value * Decimal(10000000)
    return value


def _format_inr(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"


def _evaluate_financial_requirement(
    req: TenderRequirement,
    financials: list[CompanyFinancial],
) -> RequirementEvaluationResult:
    required_amount = _parse_inr_amount(req.requirement_text)
    years_match = _YEARS_RE.search(req.requirement_text)
    required_years = int(years_match.group(1)) if years_match else 3

    if not financials:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.UNKNOWN.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary="No financial turnover records found in Company DNA.",
            calculation_detail=f"Required: {required_years} financial years; Available: 0 years.",
            explanation="UNKNOWN — company financial evidence is missing.",
            corrective_action=f"Add at least {required_years} years of turnover records in Company DNA.",
        )

    sorted_fin = sorted(financials, key=lambda f: f.financial_year, reverse=True)
    if len(sorted_fin) < required_years:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.UNKNOWN.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=(
                f"Turnover records available for {len(sorted_fin)} year(s): "
                + ", ".join(f"{f.financial_year} ({_format_inr(f.annual_turnover_inr)})" for f in sorted_fin)
            ),
            calculation_detail=(
                f"Required {required_years} financial years; only {len(sorted_fin)} recorded."
            ),
            explanation="UNKNOWN — insufficient financial evidence for the required period.",
            corrective_action=(
                f"Add {required_years - len(sorted_fin)} more financial year record(s) in Company DNA."
            ),
        )

    window = sorted_fin[:required_years]
    avg_turnover = (
        sum((f.annual_turnover_inr for f in window), Decimal("0.00")) / Decimal(required_years)
    ).quantize(Decimal("0.01"))
    evidence_summary = ", ".join(
        f"{f.financial_year}: {_format_inr(f.annual_turnover_inr)} ({f.evidence_status})"
        for f in window
    )

    if required_amount is None:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=evidence_summary,
            calculation_detail=f"{required_years}-year average turnover: {_format_inr(avg_turnover)}",
            explanation="REVIEW — financial clause threshold could not be parsed unambiguously.",
            corrective_action="Verify exact turnover threshold against audited financial statements.",
        )

    calc = (
        f"{required_years}-year average turnover = {_format_inr(avg_turnover)} "
        f"vs required {_format_inr(required_amount)}"
    )
    if avg_turnover < required_amount:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.FAIL.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=evidence_summary,
            calculation_detail=calc,
            explanation=(
                f"FAIL — {required_years}-year average turnover ({_format_inr(avg_turnover)}) "
                f"is below the required {_format_inr(required_amount)}."
            ),
            corrective_action="Verify whether consortium/relaxation rules apply or mark as no-bid.",
        )

    all_backed = all(
        f.evidence_status == EvidenceStatus.VERIFIED.value or f.audited_statement_available
        for f in window
    )
    if not all_backed:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=evidence_summary,
            calculation_detail=calc,
            explanation=(
                "REVIEW — self-declared turnover meets threshold, but audited/verified evidence "
                "is incomplete."
            ),
            corrective_action="Attach audited financial statements for all evaluated years.",
        )

    return RequirementEvaluationResult(
        tender_requirement_id=req.id,
        status=EligibilityStatus.PASS.value,
        page_number=req.page_number,
        source_excerpt=req.source_excerpt,
        company_evidence_summary=evidence_summary,
        calculation_detail=calc,
        explanation=(
            f"PASS — {required_years}-year average turnover ({_format_inr(avg_turnover)}) "
            f"satisfies the minimum {_format_inr(required_amount)}."
        ),
        corrective_action="Include audited financial statements for the evaluated years in the bid.",
    )


def _evaluate_certification_requirement(
    req: TenderRequirement,
    profile: CompanyProfile | None,
    certifications: list[CompanyCertification],
) -> RequirementEvaluationResult:
    text_lower = req.requirement_text.lower()
    checks: list[tuple[str, str, bool, bool]] = []

    if "27001" in text_lower:
        matches = [c for c in certifications if "27001" in c.certification_type.lower()]
        checks.append(
            (
                "ISO 27001",
                matches[0].evidence_status if matches else "missing",
                bool(matches),
                any(m.evidence_status == EvidenceStatus.VERIFIED.value for m in matches),
            )
        )
    if "9001" in text_lower:
        matches = [c for c in certifications if "9001" in c.certification_type.lower()]
        checks.append(
            (
                "ISO 9001",
                matches[0].evidence_status if matches else "missing",
                bool(matches),
                any(m.evidence_status == EvidenceStatus.VERIFIED.value for m in matches),
            )
        )
    if "gst" in text_lower:
        has_gst = bool(profile and profile.gstin) or any(
            "gst" in c.certification_type.lower() for c in certifications
        )
        verified_gst = any(
            "gst" in c.certification_type.lower()
            and c.evidence_status == EvidenceStatus.VERIFIED.value
            for c in certifications
        ) or bool(profile and profile.gstin)
        checks.append(("GST Registration", "recorded" if has_gst else "missing", has_gst, verified_gst))
    if "pan" in text_lower:
        has_pan = bool(profile and profile.pan) or any(
            "pan" in c.certification_type.lower() for c in certifications
        )
        checks.append(("PAN", "recorded" if has_pan else "missing", has_pan, has_pan))
    if "oem" in text_lower:
        matches = [c for c in certifications if "oem" in c.certification_type.lower()]
        checks.append(
            (
                "OEM Authorization",
                matches[0].evidence_status if matches else "missing",
                bool(matches),
                any(m.evidence_status == EvidenceStatus.VERIFIED.value for m in matches),
            )
        )

    if not checks:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=f"{len(certifications)} certification(s) recorded in Company DNA.",
            calculation_detail=None,
            explanation="REVIEW — certification requirement needs manual verification against Company DNA.",
            corrective_action="Review clause and attach the corresponding certificate.",
        )

    missing = [name for name, _, present, _ in checks if not present]
    unverified = [name for name, _, present, verified in checks if present and not verified]
    evidence_summary = "; ".join(f"{name}: {state}" for name, state, _, _ in checks)

    if missing:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.UNKNOWN.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=evidence_summary,
            calculation_detail=f"Missing: {', '.join(missing)}",
            explanation=f"UNKNOWN — missing evidence for {', '.join(missing)}.",
            corrective_action=f"Add or upload {', '.join(missing)} in Company DNA.",
        )

    if unverified:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=evidence_summary,
            calculation_detail=f"Unverified self-declared items: {', '.join(unverified)}",
            explanation="REVIEW — certification is self-declared and requires verified certificate evidence.",
            corrective_action=f"Verify {', '.join(unverified)} certificate before submission.",
        )

    return RequirementEvaluationResult(
        tender_requirement_id=req.id,
        status=EligibilityStatus.PASS.value,
        page_number=req.page_number,
        source_excerpt=req.source_excerpt,
        company_evidence_summary=evidence_summary,
        calculation_detail=f"Matched {len(checks)}/{len(checks)} required credentials.",
        explanation="PASS — required certifications/registrations are present in Company DNA.",
        corrective_action="Attach copies of the verified certificates with the bid.",
    )


def _evaluate_experience_requirement(
    req: TenderRequirement,
    projects: list[CompanyProject],
) -> RequirementEvaluationResult:
    if not projects:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.UNKNOWN.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary="No project experience records found in Company DNA.",
            calculation_detail="0 projects recorded.",
            explanation="UNKNOWN — project experience evidence is unavailable.",
            corrective_action="Add completed project records with work orders and completion certificates.",
        )

    count_match = _PROJECT_COUNT_RE.search(req.requirement_text)
    required_count = int(count_match.group(1)) if count_match else 1
    completed = [p for p in projects if p.completion_status.lower() == "completed"]
    evidenced = [p for p in completed if p.has_work_order or p.has_completion_certificate]

    summary = f"{len(completed)} completed project(s) recorded ({len(evidenced)} with work order/completion cert)."
    calc = f"Required >= {required_count} project(s); Available completed = {len(completed)}"

    if len(completed) < required_count:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.FAIL.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=summary,
            calculation_detail=calc,
            explanation=f"FAIL — {len(completed)} completed project(s) found vs {required_count} required.",
            corrective_action="Add missing historical projects if available, or evaluate consortium eligibility.",
        )

    if len(evidenced) < required_count:
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=summary,
            calculation_detail=calc,
            explanation="REVIEW — project count meets threshold, but work order/completion certificate flags are incomplete.",
            corrective_action="Attach work orders and completion certificates to confirm similar-work eligibility.",
        )

    return RequirementEvaluationResult(
        tender_requirement_id=req.id,
        status=EligibilityStatus.PASS.value,
        page_number=req.page_number,
        source_excerpt=req.source_excerpt,
        company_evidence_summary=summary,
        calculation_detail=calc,
        explanation=f"PASS — {len(evidenced)} evidenced completed project(s) meet the count requirement ({required_count}).",
        corrective_action="Confirm domain similarity of selected projects and include completion certificates.",
    )


def evaluate_requirement(
    req: TenderRequirement,
    *,
    profile: CompanyProfile | None,
    services: list[CompanyService],
    financials: list[CompanyFinancial],
    projects: list[CompanyProject],
    certifications: list[CompanyCertification],
) -> RequirementEvaluationResult:
    if req.category == RequirementCategory.FINANCIAL.value:
        return _evaluate_financial_requirement(req, financials)
    if req.category == RequirementCategory.CERTIFICATION.value:
        return _evaluate_certification_requirement(req, profile, certifications)
    if req.category == RequirementCategory.EXPERIENCE.value:
        return _evaluate_experience_requirement(req, projects)

    if req.category == RequirementCategory.TECHNICAL.value:
        if not services:
            return RequirementEvaluationResult(
                tender_requirement_id=req.id,
                status=EligibilityStatus.UNKNOWN.value,
                page_number=req.page_number,
                source_excerpt=req.source_excerpt,
                company_evidence_summary="No technical capabilities recorded in Company DNA.",
                calculation_detail=None,
                explanation="UNKNOWN — company technical capabilities are missing.",
                corrective_action="Add technical services/capabilities in Company DNA.",
            )
        req_lower = req.requirement_text.lower()
        matched_services = [
            s.category
            for s in services
            if any(word in req_lower for word in s.category.lower().split() if len(word) >= 3)
        ]
        if matched_services:
            return RequirementEvaluationResult(
                tender_requirement_id=req.id,
                status=EligibilityStatus.REVIEW.value,
                page_number=req.page_number,
                source_excerpt=req.source_excerpt,
                company_evidence_summary=f"Matching capabilities: {', '.join(matched_services)}",
                calculation_detail=None,
                explanation="REVIEW — capability match found; technical compliance against detailed specifications requires human review.",
                corrective_action="Prepare technical compliance matrix referencing these capabilities.",
            )
        return RequirementEvaluationResult(
            tender_requirement_id=req.id,
            status=EligibilityStatus.REVIEW.value,
            page_number=req.page_number,
            source_excerpt=req.source_excerpt,
            company_evidence_summary=f"Recorded capabilities: {', '.join(s.category for s in services)}",
            calculation_detail=None,
            explanation="REVIEW — no direct keyword overlap with Company DNA categories; confirm technical fit.",
            corrective_action="Review technical specification clause and update Company DNA capabilities if applicable.",
        )

    return RequirementEvaluationResult(
        tender_requirement_id=req.id,
        status=EligibilityStatus.REVIEW.value,
        page_number=req.page_number,
        source_excerpt=req.source_excerpt,
        company_evidence_summary="Commercial / procedural tender condition.",
        calculation_detail=None,
        explanation="REVIEW — commercial, deadline, or submission condition requires human confirmation.",
        corrective_action="Confirm operational readiness, EMD/security arrangement, and submission timeline.",
    )


def compute_company_tender_match(
    *,
    organization: Organization,
    profile: CompanyProfile | None,
    services: list[CompanyService],
    financials: list[CompanyFinancial],
    projects: list[CompanyProject],
    certifications: list[CompanyCertification],
    tender: TenderDocument,
    requirements: list[TenderRequirement],
    assessments: list[RequirementEvaluationResult],
    weights: dict[str, float] | None = None,
) -> MatchScoreResult:
    active_weights = weights or dict(DEFAULT_WEIGHTS)
    req_text_blob = " ".join(r.requirement_text.lower() for r in requirements) + " " + (tender.title or "").lower()

    # 1. Technical capability (0-100)
    matching_evidence: list[str] = []
    missing_information: list[str] = []
    qualification_gaps: list[str] = []

    if not services:
        technical_score = 0.0
        missing_information.append("No technical capabilities recorded in Company DNA.")
    else:
        matched_cats = [
            s.category
            for s in services
            if any(token in req_text_blob for token in s.category.lower().split() if len(token) >= 3)
        ]
        if matched_cats:
            technical_score = min(100.0, 70.0 + 10.0 * len(matched_cats))
            matching_evidence.append(f"Technical capability alignment: {', '.join(matched_cats)}")
        else:
            technical_score = 40.0

    # 2. Experience score (0-100)
    if not projects:
        experience_score = 0.0
        missing_information.append("No project experience recorded in Company DNA.")
    else:
        completed = [p for p in projects if p.completion_status.lower() == "completed"]
        gov_or_edu = [
            p
            for p in completed
            if p.client_category.lower() in {"government", "university", "college", "school", "research_institute"}
        ]
        experience_score = min(100.0, 45.0 + 20.0 * len(completed) + 15.0 * len(gov_or_edu))
        if completed:
            matching_evidence.append(
                f"{len(completed)} completed project(s), {len(gov_or_edu)} in government/education sector"
            )

    # 3. Scope alignment (0-100)
    if services and projects:
        scope_score = min(100.0, (technical_score * 0.6) + (experience_score * 0.4))
    elif services or projects:
        scope_score = 50.0
    else:
        scope_score = 0.0

    # 4. Financial fit (0-100)
    fin_assessments = [
        a
        for a, r in zip(assessments, requirements, strict=False)
        if r.category == RequirementCategory.FINANCIAL.value
    ]
    if not financials:
        financial_score = 0.0
        missing_information.append("No financial turnover records in Company DNA.")
    elif any(a.status == EligibilityStatus.PASS.value for a in fin_assessments):
        financial_score = 100.0
        matching_evidence.append("Financial turnover meets tender threshold.")
    elif any(a.status == EligibilityStatus.FAIL.value for a in fin_assessments):
        financial_score = 20.0
        qualification_gaps.append("Average annual turnover below tender requirement.")
    elif any(a.status == EligibilityStatus.UNKNOWN.value for a in fin_assessments):
        financial_score = 45.0
        missing_information.append("Insufficient multi-year financial turnover records.")
    else:
        financial_score = 70.0

    # 5. Geographic fit (0-100) — Hyderabad/Telangana pilot prioritization
    org_loc = f"{organization.city or ''} {organization.state or ''} {profile.registered_office if profile else ''}".lower()
    if any(loc in org_loc for loc in ("hyderabad", "telangana")) and any(
        loc in req_text_blob for loc in ("telangana", "hyderabad", "ts")
    ):
        geographic_score = 100.0
        matching_evidence.append("Geographic match: Hyderabad / Telangana.")
    elif organization.state or (profile and profile.registered_office):
        geographic_score = 75.0
    else:
        geographic_score = 50.0
        missing_information.append("Company city/state location not specified.")

    for a in assessments:
        if a.status in {EligibilityStatus.FAIL.value, EligibilityStatus.UNKNOWN.value}:
            qualification_gaps.append(a.explanation)

    overall = round(
        (
            technical_score * active_weights["technical"]
            + experience_score * active_weights["experience"]
            + scope_score * active_weights["scope"]
            + financial_score * active_weights["financial"]
            + geographic_score * active_weights["geographic"]
        )
        / 100.0,
        2,
    )

    return MatchScoreResult(
        overall_score=overall,
        technical_score=round(technical_score, 2),
        experience_score=round(experience_score, 2),
        scope_score=round(scope_score, 2),
        financial_score=round(financial_score, 2),
        geographic_score=round(geographic_score, 2),
        weights=active_weights,
        matching_evidence=matching_evidence,
        missing_information=missing_information,
        qualification_gaps=qualification_gaps,
    )
