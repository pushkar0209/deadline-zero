from app.models.student import (
    AcademicProfile,
    CareerPreference,
    StudentDocument,
    StudentProfile,
    StudentSkill,
)


def compute_student_completeness(
    *,
    profile: StudentProfile,
    academic: AcademicProfile,
    skills: list[StudentSkill],
    preferences: CareerPreference,
    documents: list[StudentDocument],
) -> tuple[int, list[str]]:
    """Compute deterministic 0-100 profile completeness score and list missing sections."""
    score = 0
    missing: list[str] = []

    if profile.current_location and profile.headline:
        score += 12
    else:
        missing.append("Personal headline and current location")

    if profile.github_url or profile.linkedin_url or profile.portfolio_url:
        score += 8
    else:
        missing.append("GitHub, LinkedIn, or portfolio link")

    academic_fields = [
        academic.college_name,
        academic.degree,
        academic.branch,
        academic.current_year,
        academic.graduation_year,
        academic.cgpa_or_percentage,
    ]
    filled_academic = sum(1 for item in academic_fields if item is not None and str(item).strip())
    score += round((filled_academic / len(academic_fields)) * 30)
    if filled_academic < len(academic_fields):
        missing.append("Complete academic details (college, degree, branch, year, CGPA)")

    if len(skills) >= 3:
        score += 20
    elif len(skills) > 0:
        score += len(skills) * 6
        missing.append("Add at least 3 technical or soft skills")
    else:
        missing.append("Add your skills")

    pref_hits = sum(
        1
        for group in (
            preferences.interests,
            preferences.preferred_opportunity_types,
            preferences.preferred_work_modes,
        )
        if len(group) > 0
    )
    score += round((pref_hits / 3) * 20)
    if pref_hits < 3:
        missing.append("Career interests, opportunity types, and work mode preferences")

    if len(documents) > 0:
        score += 10
    else:
        missing.append("Upload a resume or academic certificate")

    return min(100, score), missing
