from datetime import UTC, datetime, timedelta

from app.models.radar import Opportunity
from app.models.student import AcademicProfile, CareerPreference, StudentProfile, StudentSkill
from app.models.student_platform import StudentApplication
from app.services.llm_client import generate_llm_text, is_llm_configured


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


async def answer_student_career_question_ai(
    *,
    question: str,
    profile: StudentProfile | None,
    academic: AcademicProfile | None,
    skills: list[StudentSkill],
    preferences: CareerPreference | None,
    opportunities: list[Opportunity],
    applications: list[StudentApplication],
    history: list[dict] | None = None,
) -> dict:
    fallback = answer_student_career_question(
        question=question,
        profile=profile,
        academic=academic,
        skills=skills,
        preferences=preferences,
        opportunities=opportunities,
        applications=applications,
    )
    if not is_llm_configured():
        return fallback

    opp_lines = []
    source_links: list[dict[str, str]] = []
    for opp in opportunities[:15]:
        dl = opp.submission_deadline.strftime("%Y-%m-%d") if opp.submission_deadline else "TBD"
        url = opp.official_apply_url or opp.original_url
        opp_lines.append(
            f"- {opp.title} | Org: {opp.issuing_authority} | Category: {opp.category} | Mode: {opp.work_mode} | Deadline: {dl} | Status: {opp.verification_status} | URL: {url}"
        )
        source_links.append({"title": opp.title, "url": url})

    app_lines = [
        f"- {a.title} ({a.organization_name}) | Status: {a.status} | Deadline: {a.deadline_at.strftime('%Y-%m-%d') if a.deadline_at else 'TBD'}"
        for a in applications[:15]
    ]
    history_text = "\n".join(
        f"{m.get('role', 'user')}: {m.get('content', '')}" for m in (history or [])[-6:]
    )

    system_prompt = (
        "You are DEADLINE ZERO's AI Career Assistant for college students. "
        "Answer clearly, concisely, and actionably using ONLY the authorized student profile, tracked applications, "
        "and verified opportunity records provided below. NEVER fabricate opportunities, deadlines, or URLs. "
        "Always remind the student to confirm final eligibility on the official portal."
    )
    user_prompt = (
        f"Student Profile: Degree={academic.degree if academic else 'N/A'}, Branch={academic.branch if academic else 'N/A'}, "
        f"Year={academic.current_year if academic else 'N/A'}, CGPA={academic.cgpa_or_percentage if academic else 'N/A'}, "
        f"Skills={[s.name for s in skills]}, Interests={preferences.interests if preferences else []}\n\n"
        f"Active Opportunities ({len(opportunities)} total, top 15 shown):\n"
        + ("\n".join(opp_lines) if opp_lines else "None currently published.")
        + "\n\nTracked Applications:\n"
        + ("\n".join(app_lines) if app_lines else "None yet.")
        + (f"\n\nRecent Conversation:\n{history_text}" if history_text else "")
        + f"\n\nStudent Question: {question.strip()}"
    )

    ai_text = await generate_llm_text(system_prompt=system_prompt, user_prompt=user_prompt)
    if not ai_text:
        return fallback

    return {
        "answer": ai_text,
        "source_links": fallback["source_links"] or source_links[:5],
    }
