import io
import re
import xml.etree.ElementTree as ET
import zipfile

import pymupdf

from app.services.llm_client import generate_llm_json, is_llm_configured

SKILL_LEXICON = [
    "Python",
    "Java",
    "C++",
    "C",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Node.js",
    "FastAPI",
    "Django",
    "Flask",
    "SQL",
    "PostgreSQL",
    "MongoDB",
    "Redis",
    "Docker",
    "Kubernetes",
    "AWS",
    "GCP",
    "Azure",
    "Git",
    "Machine Learning",
    "Deep Learning",
    "PyTorch",
    "TensorFlow",
    "Scikit-Learn",
    "NLP",
    "Data Science",
    "Pandas",
    "NumPy",
    "Android",
    "Kotlin",
    "Flutter",
    "Cybersecurity",
    "Linux",
    "HTML",
    "CSS",
    "Tailwind",
]


def extract_resume_text(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        doc = pymupdf.open(stream=content, filetype="pdf")
        text = "\n".join(page.get_text("text") or "" for page in doc)
        doc.close()
        return text.strip()
    if lower.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs = []
        for elem in root.iter():
            if elem.tag.endswith("}t") and elem.text:
                paragraphs.append(elem.text)
        return " ".join(paragraphs).strip()
    if lower.endswith(".txt"):
        return content.decode("utf-8", errors="ignore").strip()
    raise ValueError("Unsupported resume format. Please upload PDF or DOCX.")


def analyze_resume_content(
    *,
    text: str,
    target_title: str | None = None,
    target_description: str | None = None,
    target_skills: list[str] | None = None,
) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    lower_text = text.lower()

    extracted_skills = [
        skill for skill in SKILL_LEXICON if re.search(rf"(?<!\w){re.escape(skill.lower())}(?!\w)", lower_text)
    ]

    education = [
        line
        for line in lines
        if any(
            kw in line.lower()
            for kw in ("b.tech", "b.e.", "bca", "mca", "b.sc", "m.sc", "cgpa", "university", "college", "institute")
        )
    ][:8]
    projects = [
        line
        for line in lines
        if any(kw in line.lower() for kw in ("project", "built", "developed", "github", "deployed"))
    ][:8]
    experience = [
        line
        for line in lines
        if any(kw in line.lower() for kw in ("intern", "experience", "worked", "engineer", "developer"))
    ][:8]
    certifications = [
        line
        for line in lines
        if any(kw in line.lower() for kw in ("certif", "aws", "coursera", "nptel", "google", "microsoft"))
    ][:8]

    completeness = 0
    ats_feedback: list[str] = []
    checklist: list[str] = []

    if len(text) >= 300:
        completeness += 20
    else:
        ats_feedback.append("Resume text is very brief; expand project impact and technical depth.")
        checklist.append("Add measurable bullet points (metrics, latency, users, accuracy).")

    if extracted_skills:
        completeness += min(25, len(extracted_skills) * 4)
    else:
        ats_feedback.append("No clear technical skill keywords detected.")
        checklist.append("Include a dedicated Technical Skills section.")

    if education:
        completeness += 20
    else:
        checklist.append("Include degree, branch, college, graduation year, and CGPA.")

    if projects:
        completeness += 20
    else:
        checklist.append("Add 2-3 technical projects with tech stack and GitHub links.")

    if experience or certifications:
        completeness += 15
    else:
        checklist.append("Include internships, hackathons, or verified certifications.")

    missing_keywords: list[str] = []
    if target_skills or target_description:
        required = list(target_skills or [])
        if target_description:
            desc_lower = target_description.lower()
            for sk in SKILL_LEXICON:
                if sk.lower() in desc_lower and sk not in required:
                    required.append(sk)
        extracted_lower = {s.lower() for s in extracted_skills}
        missing_keywords = [sk for sk in required if sk.lower() not in extracted_lower]
        if missing_keywords:
            ats_feedback.append(
                f"For '{target_title or 'selected role'}', missing keywords: {', '.join(missing_keywords)}."
            )
            checklist.append(
                f"Highlight experience or projects covering: {', '.join(missing_keywords[:5])}."
            )
        else:
            ats_feedback.append(
                f"Your resume covers all tracked keywords for '{target_title or 'selected role'}'."
            )

    ats_feedback.append(
        "Note: Resume completeness and ATS feedback are advisory only and do not guarantee shortlisting or placement."
    )

    return {
        "extracted_skills": extracted_skills,
        "extracted_education": education,
        "extracted_projects": projects,
        "extracted_experience": experience,
        "extracted_certifications": certifications,
        "completeness_score": min(100, completeness),
        "ats_feedback": ats_feedback,
        "missing_keywords": missing_keywords,
        "improvement_checklist": checklist,
    }


async def analyze_resume_content_ai(
    *,
    text: str,
    target_title: str | None = None,
    target_description: str | None = None,
    target_skills: list[str] | None = None,
) -> dict:
    baseline = analyze_resume_content(
        text=text,
        target_title=target_title,
        target_description=target_description,
        target_skills=target_skills,
    )
    if not is_llm_configured():
        return baseline

    system_prompt = (
        "You are an expert technical resume reviewer for college students. "
        "Extract structured resume sections and provide practical, honest ATS-oriented feedback. "
        "Never claim a resume has a guaranteed ATS score or guaranteed placement outcome. "
        "Return JSON with keys: extracted_skills (list[str]), extracted_education (list[str]), "
        "extracted_projects (list[str]), extracted_experience (list[str]), extracted_certifications (list[str]), "
        "ats_feedback (list[str]), missing_keywords (list[str]), improvement_checklist (list[str])."
    )
    user_prompt = (
        f"Target Role: {target_title or 'General Student Tech/Career Role'}\n"
        f"Target Skills: {target_skills or []}\n"
        f"Target Description: {(target_description or '')[:2000]}\n\n"
        f"Resume Text:\n{text[:7000]}"
    )
    llm_data = await generate_llm_json(system_prompt=system_prompt, user_prompt=user_prompt)
    if not llm_data:
        return baseline

    def _merge_str_list(key: str, limit: int = 25) -> list[str]:
        base = list(baseline.get(key) or [])
        extra = llm_data.get(key)
        if not isinstance(extra, list):
            return base
        seen = {item.lower() for item in base}
        for item in extra:
            val = str(item).strip()
            if val and val.lower() not in seen:
                seen.add(val.lower())
                base.append(val)
        return base[:limit]

    merged_feedback = _merge_str_list("ats_feedback", 10)
    disclaimer = (
        "Note: Resume completeness and ATS feedback are advisory only and do not guarantee shortlisting or placement."
    )
    if disclaimer not in merged_feedback:
        merged_feedback.append(disclaimer)

    return {
        "extracted_skills": _merge_str_list("extracted_skills", 40),
        "extracted_education": _merge_str_list("extracted_education", 10),
        "extracted_projects": _merge_str_list("extracted_projects", 10),
        "extracted_experience": _merge_str_list("extracted_experience", 10),
        "extracted_certifications": _merge_str_list("extracted_certifications", 10),
        "completeness_score": baseline["completeness_score"],
        "ats_feedback": merged_feedback,
        "missing_keywords": _merge_str_list("missing_keywords", 20),
        "improvement_checklist": _merge_str_list("improvement_checklist", 12),
    }
