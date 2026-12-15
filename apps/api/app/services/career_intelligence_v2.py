from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.integrations import AIUsageLog
from app.services.llm_client import generate_llm_json, is_llm_configured

ROLE_SKILL_BENCHMARKS: dict[str, list[str]] = {
    "AI/ML Engineer": ["Python", "PyTorch", "Scikit-Learn", "Machine Learning", "SQL", "FastAPI", "Docker", "Git"],
    "Software Engineer": ["Python", "Java", "C++", "SQL", "Git", "Docker", "REST APIs", "System Design"],
    "Full-Stack Developer": ["TypeScript", "React", "Next.js", "Node.js", "PostgreSQL", "Tailwind", "Docker", "Git"],
    "Data Scientist": ["Python", "Pandas", "NumPy", "SQL", "Scikit-Learn", "Machine Learning", "Data Visualization", "Git"],
    "Android Developer": ["Kotlin", "Java", "Android", "REST APIs", "SQL", "Git", "Firebase"],
    "Cloud Engineer": ["Linux", "Docker", "Kubernetes", "AWS", "GCP", "Python", "CI/CD", "Terraform"],
    "Cybersecurity Analyst": ["Linux", "Networking", "Python", "Cybersecurity", "OWASP", "SIEM", "SQL"],
}


async def _log_ai_usage(db: AsyncSession, user_id, feature: str, success: bool, tokens: int = 350) -> None:
    db.add(
        AIUsageLog(
            user_id=user_id,
            provider="gemini" if settings.gemini_api_key else ("openai" if settings.openai_api_key else "deterministic"),
            model=settings.ai_model if is_llm_configured() else "rule-engine-v1",
            feature=feature,
            estimated_tokens=tokens if is_llm_configured() else 0,
            success=success,
        )
    )


async def generate_skill_gap_report(
    db: AsyncSession,
    *,
    user_id,
    target_role: str,
    current_skills: list[str],
) -> dict:
    required = ROLE_SKILL_BENCHMARKS.get(target_role, ROLE_SKILL_BENCHMARKS["Software Engineer"])
    cur_lower = {s.lower() for s in current_skills}
    missing = [s for s in required if s.lower() not in cur_lower]
    matched_count = len(required) - len(missing)
    readiness = round((matched_count / max(1, len(required))) * 100)

    suggested_projects = [
        {
            "title": f"{target_role} Portfolio Capstone",
            "stack": (missing[:3] or required[:3]),
            "problem_statement": f"Build a production-ready application demonstrating {', '.join(missing[:3] or required[:3])}.",
            "deliverables": ["Deployed live demo", "Automated tests", "Architecture README with benchmarks"],
        }
    ]

    if is_llm_configured():
        llm_out = await generate_llm_json(
            system_prompt=(
                "You are a career intelligence advisor for engineering students. "
                "Return JSON with keys: learning_order (list[str]), suggested_projects (list of {title, stack, problem_statement, deliverables})."
            ),
            user_prompt=f"Target role: {target_role}\nCurrent skills: {current_skills}\nMissing skills: {missing}",
        )
        if llm_out:
            await _log_ai_usage(db, user_id, "skill_gap", True)
            return {
                "target_role": target_role,
                "current_skills": current_skills,
                "required_skills": required,
                "missing_skills": missing,
                "learning_order": [str(x) for x in (llm_out.get("learning_order") or missing)][:10],
                "suggested_projects": llm_out.get("suggested_projects") or suggested_projects,
                "readiness_score": readiness,
            }

    await _log_ai_usage(db, user_id, "skill_gap", True, tokens=0)
    return {
        "target_role": target_role,
        "current_skills": current_skills,
        "required_skills": required,
        "missing_skills": missing,
        "learning_order": missing,
        "suggested_projects": suggested_projects,
        "readiness_score": readiness,
    }


async def generate_learning_roadmap(
    db: AsyncSession,
    *,
    user_id,
    target_role: str,
    current_skills: list[str],
    weekly_hours: int = 10,
    duration_weeks: int = 6,
) -> list[dict]:
    required = ROLE_SKILL_BENCHMARKS.get(target_role, ROLE_SKILL_BENCHMARKS["Software Engineer"])
    cur_lower = {s.lower() for s in current_skills}
    focus_skills = [s for s in required if s.lower() not in cur_lower] or required

    if is_llm_configured():
        llm_out = await generate_llm_json(
            system_prompt=(
                "Create a structured weekly career roadmap for a college student. "
                "Clearly label external resources as third-party. "
                "Return JSON with key `weeks`: list of {week: int, goal: str, skills: list[str], "
                "third_party_resources: list[str], project_milestone: str}."
            ),
            user_prompt=(
                f"Role: {target_role}, Duration: {duration_weeks} weeks, Hours/week: {weekly_hours}, "
                f"Current skills: {current_skills}, Focus skills: {focus_skills}"
            ),
        )
        if llm_out and isinstance(llm_out.get("weeks"), list):
            await _log_ai_usage(db, user_id, "career_roadmap", True)
            return llm_out["weeks"][:duration_weeks]

    await _log_ai_usage(db, user_id, "career_roadmap", True, tokens=0)
    weeks: list[dict] = []
    for idx in range(duration_weeks):
        skill = focus_skills[idx % len(focus_skills)]
        weeks.append(
            {
                "week": idx + 1,
                "goal": f"Master core {skill} concepts and apply them in {target_role} workflows ({weekly_hours} hrs).",
                "skills": [skill],
                "third_party_resources": [f"[Third-Party] Official {skill} documentation & interactive exercises"],
                "project_milestone": f"Ship Week {idx + 1} feature using {skill} with unit tests.",
            }
        )
    return weeks


async def generate_interview_questions(
    db: AsyncSession,
    *,
    user_id,
    target_role: str,
    session_type: str,
    skills: list[str],
) -> list[dict]:
    if is_llm_configured():
        llm_out = await generate_llm_json(
            system_prompt=(
                "Generate 5 realistic interview questions for a college student. "
                "Return JSON with key `questions`: list of {id: int, question: str, focus_area: str}."
            ),
            user_prompt=f"Role: {target_role}, Type: {session_type}, Skills: {skills}",
        )
        if llm_out and isinstance(llm_out.get("questions"), list):
            await _log_ai_usage(db, user_id, "interview_questions", True)
            return llm_out["questions"][:6]

    await _log_ai_usage(db, user_id, "interview_questions", True, tokens=0)
    top_skill = skills[0] if skills else "Python"
    return [
        {"id": 1, "question": f"Walk through a challenging {top_skill} project you built and the architecture trade-offs you made.", "focus_area": "Project Depth"},
        {"id": 2, "question": f"How would you design and scale an API for a {target_role} workload?", "focus_area": "System Design"},
        {"id": 3, "question": f"Explain a bug or performance bottleneck you diagnosed in {top_skill} and how you verified the fix.", "focus_area": "Debugging"},
        {"id": 4, "question": "Describe a time you worked under a tight deadline (such as a hackathon or exam project).", "focus_area": "Behavioral / HR"},
        {"id": 5, "question": f"Which key metrics or tests do you check before shipping {target_role} code to production?", "focus_area": "Engineering Quality"},
    ]
