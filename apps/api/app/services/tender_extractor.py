import re
from dataclasses import dataclass

from app.models.tender import RequirementCategory
from app.services.tender_processor import ExtractedPage


@dataclass
class ExtractedRequirementItem:
    category: str
    title: str
    requirement_text: str
    is_mandatory: bool
    page_number: int
    source_excerpt: str
    extraction_confidence: float


_CATEGORY_RULES: list[tuple[str, str, re.Pattern[str], bool, float]] = [
    (
        RequirementCategory.TENDER_ID.value,
        "Tender Reference / ID",
        re.compile(r"\b(?:tender\s*(?:id|no\.?|number|ref)|nit\s*no\.?|rfp\s*no\.?)\s*[:\-]?\s*([A-Z0-9\/\-]{4,})", re.IGNORECASE),
        False,
        0.92,
    ),
    (
        RequirementCategory.ISSUING_AUTHORITY.value,
        "Issuing Authority",
        re.compile(r"(?:issuing\s*authority|invited\s*by|department|university|institute)\s*[:\-]\s*(.+)", re.IGNORECASE),
        False,
        0.88,
    ),
    (
        RequirementCategory.DEADLINE.value,
        "Submission Deadline",
        re.compile(r"(?:submission\s*deadline|last\s*date\s*(?:of|for)\s*submission|closing\s*date|due\s*date)\s*[:\-]?\s*(.+)", re.IGNORECASE),
        True,
        0.93,
    ),
    (
        RequirementCategory.FINANCIAL.value,
        "Minimum Turnover / Financial Criteria",
        re.compile(r"(?:minimum\s*(?:average\s*)?annual\s*turnover|turnover|net\s*worth).{0,180}", re.IGNORECASE),
        True,
        0.90,
    ),
    (
        RequirementCategory.EXPERIENCE.value,
        "Similar Project Experience",
        re.compile(r"(?:similar\s*(?:work|project|experience)|completed\s*(?:at\s*least|minimum)?\s*\d+\s*projects?|work\s*order|completion\s*certificate).{0,180}", re.IGNORECASE),
        True,
        0.86,
    ),
    (
        RequirementCategory.CERTIFICATION.value,
        "Mandatory Certifications",
        re.compile(r"(?:ISO\s*9001|ISO\s*27001|ISO\/IEC|CMMI|OEM\s*authorization|GST\s*(?:registration|certificate)|PAN).{0,160}", re.IGNORECASE),
        True,
        0.89,
    ),
    (
        RequirementCategory.EMD.value,
        "Earnest Money Deposit (EMD)",
        re.compile(r"(?:earnest\s*money\s*deposit|\bEMD\b).{0,160}", re.IGNORECASE),
        True,
        0.91,
    ),
    (
        RequirementCategory.SECURITY.value,
        "Performance Security",
        re.compile(r"(?:performance\s*(?:security|bank\s*guarantee)|\bPBG\b).{0,160}", re.IGNORECASE),
        True,
        0.87,
    ),
    (
        RequirementCategory.TECHNICAL.value,
        "Technical Specifications",
        re.compile(r"(?:technical\s*(?:specification|requirement)|campus\s*ERP|\bLMS\b|smart\s*classroom|cloud|cybersecurity|network).{0,180}", re.IGNORECASE),
        True,
        0.82,
    ),
    (
        RequirementCategory.SCOPE.value,
        "Scope of Work",
        re.compile(r"(?:scope\s*of\s*work|description\s*of\s*work).{0,180}", re.IGNORECASE),
        False,
        0.84,
    ),
    (
        RequirementCategory.DOCUMENTS.value,
        "Mandatory Submission Documents",
        re.compile(r"(?:mandatory\s*documents?|documents?\s*(?:to\s*be\s*)?submitted|enclosures).{0,180}", re.IGNORECASE),
        True,
        0.83,
    ),
    (
        RequirementCategory.EVALUATION.value,
        "Evaluation Criteria",
        re.compile(r"(?:evaluation\s*criteria|QCBS|L1\s*basis|technical\s*score|weightage).{0,180}", re.IGNORECASE),
        False,
        0.84,
    ),
    (
        RequirementCategory.CONTRACT.value,
        "Contract Duration & Terms",
        re.compile(r"(?:contract\s*(?:duration|period)|period\s*of\s*contract|SLA).{0,160}", re.IGNORECASE),
        False,
        0.80,
    ),
]


def extract_requirements_from_pages(pages: list[ExtractedPage]) -> list[ExtractedRequirementItem]:
    """Extract evidence-backed tender requirements without inventing missing information."""
    results: list[ExtractedRequirementItem] = []
    seen_keys: set[tuple[str, int, str]] = set()

    for page in pages:
        if not page.text_content:
            continue
        lines = [line.strip() for line in page.text_content.splitlines() if line.strip()]
        for line in lines:
            for category, title, pattern, is_mandatory, confidence in _CATEGORY_RULES:
                match = pattern.search(line)
                if not match:
                    continue
                excerpt = line[:400]
                dedupe_key = (category, page.page_number, excerpt[:120].lower())
                if dedupe_key in seen_keys:
                    continue
                seen_keys.add(dedupe_key)
                results.append(
                    ExtractedRequirementItem(
                        category=category,
                        title=title,
                        requirement_text=excerpt,
                        is_mandatory=is_mandatory,
                        page_number=page.page_number,
                        source_excerpt=excerpt,
                        extraction_confidence=confidence,
                    )
                )

    return results
