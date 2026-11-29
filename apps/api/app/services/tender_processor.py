import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.core.config import settings
from app.models.tender import ExtractionStatus


@dataclass
class ExtractedPage:
    page_number: int
    text_content: str
    char_count: int
    is_scanned_candidate: bool


@dataclass
class ProcessedPdf:
    file_hash: str
    file_size_bytes: int
    storage_path: str
    page_count: int
    pages: list[ExtractedPage]
    ocr_required: bool
    extraction_status: str


def validate_pdf_payload(filename: str, content: bytes) -> None:
    if not filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are supported in this release")
    if len(content) == 0:
        raise ValueError("Uploaded PDF file is empty")
    if len(content) > settings.max_tender_pdf_bytes:
        raise ValueError(
            f"PDF exceeds maximum allowed size of {settings.max_tender_pdf_bytes // (1024 * 1024)} MB"
        )
    if not content.lstrip().startswith(b"%PDF-"):
        raise ValueError("File does not appear to be a valid PDF document")


def store_original_pdf(organization_id: uuid.UUID, document_id: uuid.UUID, content: bytes) -> str:
    base_dir = Path(settings.storage_dir).resolve()
    org_dir = base_dir / str(organization_id)
    org_dir.mkdir(parents=True, exist_ok=True)
    target_path = org_dir / f"{document_id}.pdf"
    target_path.write_bytes(content)
    return str(target_path)


def process_tender_pdf(
    *,
    organization_id: uuid.UUID,
    document_id: uuid.UUID,
    filename: str,
    content: bytes,
) -> ProcessedPdf:
    validate_pdf_payload(filename, content)
    file_hash = hashlib.sha256(content).hexdigest()
    storage_path = store_original_pdf(organization_id, document_id, content)

    pages: list[ExtractedPage] = []
    try:
        with pymupdf.open(stream=content, filetype="pdf") as pdf_doc:
            page_count = len(pdf_doc)
            for idx, page in enumerate(pdf_doc, start=1):
                raw_text = page.get_text("text") or ""
                cleaned_text = raw_text.strip()
                non_ws_len = len("".join(cleaned_text.split()))
                is_scanned_candidate = non_ws_len < 30
                pages.append(
                    ExtractedPage(
                        page_number=idx,
                        text_content=cleaned_text,
                        char_count=len(cleaned_text),
                        is_scanned_candidate=is_scanned_candidate,
                    )
                )
    except Exception as exc:
        raise ValueError(f"Unable to parse PDF document: {type(exc).__name__}") from exc

    total_non_ws = sum(len("".join(p.text_content.split())) for p in pages)
    all_scanned = page_count > 0 and all(p.is_scanned_candidate for p in pages)
    ocr_required = all_scanned or total_non_ws < 40
    extraction_status = (
        ExtractionStatus.OCR_REQUIRED.value if ocr_required else ExtractionStatus.EXTRACTED.value
    )

    return ProcessedPdf(
        file_hash=file_hash,
        file_size_bytes=len(content),
        storage_path=storage_path,
        page_count=page_count,
        pages=pages,
        ocr_required=ocr_required,
        extraction_status=extraction_status,
    )
