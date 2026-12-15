import io
import re
import xml.etree.ElementTree as ET
import zipfile

import pymupdf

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
