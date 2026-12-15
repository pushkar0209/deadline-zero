from dataclasses import dataclass

from app.models.radar import Opportunity
from app.models.student import (
    AcademicProfile,
    CareerPreference,
    DocumentType,
    StudentDocument,
    StudentProfile,
    StudentSkill,
)
from app.models.student_platform import (
    MatchEligibilityStatus,
    OpportunityEligibility,
    OpportunitySkill,
)


@dataclass
class StudentMatchResult:
    match_score: float
    eligibility_status: str
    satisfied_requirements: list[str]
    missing_skills: list[str]
    missing_documents: list[str]
    eligibility_concerns: list[str]
    recommended_steps: list[str]


def evaluate_student_opportunity_match(
    *,
    profile: StudentProfile | None,
    academic: AcademicProfile | None,
    skills: list[StudentSkill],
    preferences: CareerPreference | None,
    documents: list[StudentDocument],
    opportunity: Opportunity,
    opp_skills: list[OpportunitySkill],
    eligibility: OpportunityEligibility | None,
) -> StudentMatchResult:
    satisfied: list[str] = []
    missing_skills: list[str] = []
    missing_docs: list[str] = []
    concerns: list[str] = []
    steps: list[str] = []

    hard_ineligible = False
    needs_verification = False

    # 1. Academic Eligibility (40 pts)
    academic_score = 40.0
    if opportunity.is_open_to_all or eligibility is None:
        satisfied.append("Open eligibility scope (no restrictive degree/branch filter recorded)")
        if not opportunity.is_open_to_all and eligibility is None:
            needs_verification = True
            concerns.append("Detailed academic eligibility criteria not structured; verify on official portal.")
    else:
        if eligibility.eligible_degrees:
            if academic and academic.degree:
                if any(academic.degree.lower() in d.lower() or d.lower() in academic.degree.lower() for d in eligibility.eligible_degrees):
                    satisfied.append(f"Degree matches ({academic.degree})")
                else:
                    hard_ineligible = True
                    concerns.append(f"Requires degree in {', '.join(eligibility.eligible_degrees)}; profile lists {academic.degree}.")
                    academic_score -= 15.0
            else:
                needs_verification = True
                concerns.append("Add your degree in Academic Profile to verify degree eligibility.")
                academic_score -= 8.0

        if eligibility.eligible_branches:
            if academic and academic.branch:
                if any(academic.branch.lower() in b.lower() or b.lower() in academic.branch.lower() for b in eligibility.eligible_branches):
                    satisfied.append(f"Branch matches ({academic.branch})")
                else:
                    hard_ineligible = True
                    concerns.append(f"Eligible branches: {', '.join(eligibility.eligible_branches)}; profile lists {academic.branch}.")
                    academic_score -= 15.0
            else:
                needs_verification = True
                concerns.append("Add your branch/department to verify branch eligibility.")
                academic_score -= 8.0

        if eligibility.eligible_years:
            if academic and academic.current_year is not None:
                if academic.current_year in eligibility.eligible_years:
                    satisfied.append(f"Academic year {academic.current_year} is eligible")
                else:
                    hard_ineligible = True
                    concerns.append(f"Eligible years: {', '.join(map(str, eligibility.eligible_years))}; you are in year {academic.current_year}.")
                    academic_score -= 10.0
            else:
                needs_verification = True
                concerns.append("Add your current academic year to confirm year eligibility.")
                academic_score -= 5.0

        if eligibility.min_cgpa is not None:
            if academic and academic.cgpa_or_percentage is not None:
                if academic.cgpa_or_percentage >= eligibility.min_cgpa:
                    satisfied.append(f"CGPA {academic.cgpa_or_percentage} meets minimum {eligibility.min_cgpa}")
                else:
                    hard_ineligible = True
                    concerns.append(f"Minimum CGPA {eligibility.min_cgpa} required; profile lists {academic.cgpa_or_percentage}.")
                    academic_score -= 10.0
            else:
                needs_verification = True
                concerns.append(f"Minimum CGPA {eligibility.min_cgpa} specified; add your CGPA to verify.")
                academic_score -= 5.0

        if eligibility.max_active_backlogs is not None and academic:
            if academic.active_backlogs <= eligibility.max_active_backlogs:
                satisfied.append("Backlog criterion satisfied")
            else:
                hard_ineligible = True
                concerns.append(f"Active backlogs ({academic.active_backlogs}) exceed limit ({eligibility.max_active_backlogs}).")
                academic_score -= 10.0

    academic_score = max(0.0, academic_score)

    # 2. Skills Match (40 pts)
    student_skill_names = {s.name.strip().lower() for s in skills}
    if not opp_skills:
        skill_score = 32.0
        satisfied.append("No mandatory skill tags listed")
    else:
        matched_count = 0
        for req_skill in opp_skills:
            req_lower = req_skill.skill_name.strip().lower()
            if any(req_lower in st or st in req_lower for st in student_skill_names):
                matched_count += 1
                satisfied.append(f"Skill matched: {req_skill.skill_name}")
            else:
                missing_skills.append(req_skill.skill_name)
                steps.append(f"Build or showcase a project using {req_skill.skill_name}.")
        skill_score = round((matched_count / len(opp_skills)) * 40.0, 2)

    # 3. Preferences & Documents (20 pts)
    pref_score = 10.0
    if (
        preferences
        and preferences.preferred_work_modes
        and opportunity.work_mode in preferences.preferred_work_modes
    ):
        pref_score += 5.0
        satisfied.append(f"Matches preferred work mode ({opportunity.work_mode})")
    has_resume = any(d.doc_type == DocumentType.RESUME.value for d in documents)
    if has_resume:
        pref_score += 5.0
        satisfied.append("Resume uploaded in Student Documents")
    else:
        missing_docs.append("Updated Resume (PDF/DOCX)")
        steps.append("Upload your latest resume in Student Profile before applying.")

    total_score = round(min(100.0, academic_score + skill_score + pref_score), 1)

    if hard_ineligible:
        status = MatchEligibilityStatus.NOT_ELIGIBLE.value
    elif needs_verification:
        status = MatchEligibilityStatus.NEEDS_VERIFICATION.value
    elif missing_skills:
        status = MatchEligibilityStatus.LIKELY_ELIGIBLE.value
    else:
        status = MatchEligibilityStatus.ELIGIBLE.value

    if not steps:
        steps.append("Review the official application instructions and submit before the deadline.")

    return StudentMatchResult(
        match_score=total_score,
        eligibility_status=status,
        satisfied_requirements=satisfied,
        missing_skills=missing_skills,
        missing_documents=missing_docs,
        eligibility_concerns=concerns,
        recommended_steps=steps,
    )
