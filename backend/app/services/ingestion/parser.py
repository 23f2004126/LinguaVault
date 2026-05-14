from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.services.ingestion.cleaner import clean_text
from app.services.ingestion.docx_parser import parse_docx_content
from app.services.ingestion.language_detection import detect_document_language
from app.services.ingestion.pdf_parser import parse_pdf_content
from app.services.ingestion.webpage_parser import parse_webpage_url


@dataclass
class ParsedSource:
    cleaned_text: str
    detected_language: str
    needs_review: bool = False
    warning: str = ""


def extract_uploaded_text(*, filename: str, kind: str, content: bytes) -> str:
    safe_name = Path(filename).name or "uploaded-file"
    normalized_kind = kind.upper()

    if normalized_kind in {"TXT", "CSV"}:
        return content.decode("utf-8", errors="ignore")
    if normalized_kind == "PDF":
        return parse_pdf_content(content)
    if normalized_kind == "DOCX":
        return parse_docx_content(content)
    return content.decode("utf-8", errors="ignore")


def extract_web_text(*, url: str) -> str:
    return parse_webpage_url(url)


def parse_uploaded_content(*, filename: str, kind: str, content: bytes) -> ParsedSource:
    safe_name = Path(filename).name or "uploaded-file"
    try:
        raw_text = extract_uploaded_text(filename=safe_name, kind=kind, content=content)
    except Exception:
        return ParsedSource(
            cleaned_text="",
            detected_language="Unknown",
            needs_review=True,
            warning=f"We could not fully extract this {kind} file yet.",
        )

    return parse_raw_text(raw_text, fallback_context=safe_name)


def parse_web_content(*, url: str) -> ParsedSource:
    try:
        raw_text = extract_web_text(url=url)
    except Exception:
        return ParsedSource(
            cleaned_text="",
            detected_language="Unknown",
            needs_review=True,
            warning="We could not fetch webpage content yet.",
        )

    return parse_raw_text(raw_text, fallback_context=url)


def parse_raw_text(raw_text: str, *, fallback_context: str) -> ParsedSource:
    cleaned = clean_text(raw_text)
    if not cleaned:
        return ParsedSource(
            cleaned_text="",
            detected_language="Unknown",
            needs_review=True,
            warning=f"We could not find readable text in {fallback_context}.",
        )

    detected_language = detect_document_language(cleaned)
    warning = ""
    needs_review = len(cleaned.split()) < 20 or detected_language == "Unknown"
    if needs_review:
        warning = "The extracted text is short or mixed-language, so review may help."

    if detected_language == "Unknown":
        detected_language = "English"

    return ParsedSource(
        cleaned_text=cleaned,
        detected_language=detected_language,
        needs_review=needs_review,
        warning=warning,
    )
