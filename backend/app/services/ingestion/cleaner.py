from __future__ import annotations

import re


def clean_text(raw_text: str) -> str:
    normalized = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u00a0", " ").replace("\u00ad", "")
    normalized = re.sub(r"(\w)-\n(\w)", r"\1\2", normalized)

    raw_lines = [re.sub(r"\s+", " ", line).strip() for line in normalized.split("\n")]
    repeated_lines: dict[str, int] = {}
    for line in raw_lines:
        lowered = line.lower()
        if not lowered:
            continue
        repeated_lines[lowered] = repeated_lines.get(lowered, 0) + 1

    paragraphs: list[str] = []
    current_lines: list[str] = []
    seen_paragraphs: set[str] = set()

    def is_boilerplate(line: str, lowered: str) -> bool:
        if not line:
            return True
        if re.fullmatch(r"page \d+ of \d+", lowered):
            return True
        if re.fullmatch(r"page \d+", lowered):
            return True
        if re.fullmatch(r"\d+", line):
            return True
        if lowered.startswith("footer:") or lowered.startswith("header:"):
            return True
        if lowered in {"confidential", "company internal", "internal use only"}:
            return True
        if repeated_lines.get(lowered, 0) >= 3 and len(line) <= 90:
            return True
        return False

    def flush_paragraph() -> None:
        if not current_lines:
            return
        text = " ".join(current_lines)
        text = re.sub(r"\s+", " ", text).strip()
        lowered = text.lower()
        if text and lowered not in seen_paragraphs:
            paragraphs.append(text)
            seen_paragraphs.add(lowered)
        current_lines.clear()

    for raw_line in raw_lines:
        line = raw_line
        lowered = line.lower()

        if not line:
            flush_paragraph()
            continue

        if is_boilerplate(line, lowered):
            continue

        if "|" in line:
            flush_paragraph()
            current_lines.append(line)
            flush_paragraph()
            continue

        current_lines.append(line)

    flush_paragraph()
    return "\n\n".join(paragraphs)
