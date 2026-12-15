from datetime import UTC, datetime, timedelta

from app.models.radar import Opportunity
from app.models.student import AcademicProfile, CareerPreference, StudentProfile, StudentSkill
from app.models.student_platform import StudentApplication


def answer_student_career_question(
    *,
    question: str,
    profile: StudentProfile | None,
    academic: AcademicProfile | None,
    skills: list[StudentSkill],
    preferences: CareerPreference | None,
    opportunities: list[Opportunity],
    applications: list[StudentApplication],
) -> dict:
    q = question.strip().lower()
    now = datetime.now(UTC)
    skill_names = [s.name for s in skills]
    skill_lower = {s.lower() for s in skill_names}
    source_links: list[dict[str, str]] = []
    answer_parts: list[str] = []

    if any(kw in q for kw in ("deadline", "this week", "closing", "due")):
        week_end = now + timedelta(days=7)
        due_opps = [
            o
            for o in opportunities
            if o.submission_deadline and now <= o.submission_deadline <= week_end
        ][:5]
        due_apps = [
            a for a in applications if a.deadline_at and now <= a.deadline_at <= week_end
        ][:5]
        if due_opps or due_apps:
            answer_parts.append("Here are the verified deadlines within the next 7 days:")
            for o in due_opps:
                answer_parts.append(
                    f"- {o.title} ({o.issuing_authority}) — due {o.submission_deadline.strftime('%Y-%m-%d')}."
                )
                source_links.append(
                    {"title": o.title, "url": o.official_apply_url or o.original_url}
                )
            for a in due_apps:
                answer_parts.append(
                    f"- [Tracked Application] {a.title} ({a.organization_name}) — due {a.deadline_at.strftime('%Y-%m-%d')}."
                )
        else:
            answer_parts.append(
                "No opportunities or tracked applications in your workspace have deadlines within the next 7 days."
            )

    elif any(kw in q for kw in ("internship", "hackathon", "scholarship", "job", "match", "eligible")):
        cat_filter = None
        if "internship" in q:
            cat_filter = "internships"
        elif "hackathon" in q:
            cat_filter = "hackathons"
        elif "scholarship" in q:
            cat_filter = "scholarships"
        elif "job" in q:
            cat_filter = "full-time-jobs"

        candidates = [
            o for o in opportunities if not cat_filter or o.category.lower() == cat_filter
        ][:5]
        if candidates:
            answer_parts.append(
                f"Based on your profile ({academic.degree if academic and academic.degree else 'Student'} / {academic.branch if academic and academic.branch else 'Branch not set'}), here are active records from DEADLINE ZERO:"
            )
            for o in candidates:
                dl = o.submission_deadline.strftime("%Y-%m-%d") if o.submission_deadline else "Check portal"
                answer_parts.append(
                    f"- {o.title} by {o.issuing_authority} ({o.work_mode}, verification: {o.verification_status}, deadline: {dl})."
                )
                source_links.append(
                    {"title": o.title, "url": o.official_apply_url or o.original_url}
                )
        else:
            answer_parts.append(
                "No matching active opportunities are currently listed in that category. Check Opportunity Discovery or ask an administrator to add verified sources."
            )

    elif any(kw in q for kw in ("skill", "learn", "project", "resume", "placement", "prepare")):
        interests = preferences.interests if preferences else []
        answer_parts.append(
            f"Your current profile lists {len(skill_names)} skill(s): {', '.join(skill_names) if skill_names else 'none yet'}."
        )
        if interests:
            answer_parts.append(f"Your target career interests: {', '.join(interests)}.")
        if "ai" in q or "ml" in q or any("ai" in i.lower() or "machine" in i.lower() for i in interests):
            recommended = [s for s in ("Python", "PyTorch", "Scikit-Learn", "SQL", "FastAPI", "Docker") if s.lower() not in skill_lower]
            if recommended:
                answer_parts.append(f"Recommended next skills for AI/ML roles: {', '.join(recommended)}.")
            answer_parts.append(
                "Project idea: Build an end-to-end deployed ML API with FastAPI + evaluation metrics + README benchmarks."
            )
        else:
            answer_parts.append(
                "Preparation steps: 1) Upload your latest PDF/DOCX resume in Resume Analyzer, 2) Complete 2-3 deployed projects with quantified impact, 3) Practice DSA + system fundamentals for placement drives."
            )
    else:
        answer_parts.append(
            f"Profile completeness is {profile.completeness_score if profile else 0}%. "
            f"There are {len(opportunities)} active opportunity record(s) and {len(applications)} tracked application(s) in your workspace. "
            "Ask about matching internships, hackathons, scholarships, upcoming deadlines this week, skills to learn, or resume improvements."
        )

    answer_parts.append(
        "Note: Always verify final eligibility and deadlines directly on the official application portal."
    )
    return {
        "answer": "\n".join(answer_parts),
        "source_links": source_links,
    }
