from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader


def parse_pdf_content(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    pages: list[str] = []

    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text)

    return "\n\n".join(pages)
