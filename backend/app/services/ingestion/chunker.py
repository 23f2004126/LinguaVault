from __future__ import annotations


def _window_words(words: list[str], *, max_words: int, overlap_words: int) -> list[str]:
    if not words:
        return []

    chunks: list[str] = []
    step = max(max_words - overlap_words, 1)
    for index in range(0, len(words), step):
        chunk_words = words[index : index + max_words]
        if not chunk_words:
            continue
        chunks.append(" ".join(chunk_words))
        if index + max_words >= len(words):
            break
    return chunks


def chunk_text(text: str, max_words: int = 160, overlap_words: int = 30) -> list[str]:
    paragraphs = [paragraph.strip() for paragraph in text.split("\n\n") if paragraph.strip()]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current_words: list[str] = []

    for paragraph in paragraphs:
        paragraph_words = paragraph.split()
        if not paragraph_words:
            continue

        if len(paragraph_words) > max_words:
            if current_words:
                chunks.append(" ".join(current_words))
                current_words = []
            chunks.extend(_window_words(paragraph_words, max_words=max_words, overlap_words=overlap_words))
            continue

        if len(current_words) + len(paragraph_words) <= max_words:
            current_words.extend(paragraph_words)
            continue

        if current_words:
            chunks.append(" ".join(current_words))
        current_words = paragraph_words.copy()

    if current_words:
        chunks.append(" ".join(current_words))

    return chunks
