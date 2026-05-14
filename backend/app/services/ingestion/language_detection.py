from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_BENGALI = re.compile(r"[\u0980-\u09FF]")
_TAMIL = re.compile(r"[\u0B80-\u0BFF]")
_TELUGU = re.compile(r"[\u0C00-\u0C7F]")
_GUJARATI = re.compile(r"[\u0A80-\u0AFF]")
_ARABIC = re.compile(r"[\u0600-\u06FF]")
_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_HIRAGANA_KATAKANA = re.compile(r"[\u3040-\u30FF]")
_CJK = re.compile(r"[\u4E00-\u9FFF]")

_LANGUAGE_MARKERS = {
    "Spanish": (" que ", " para ", " como ", " politica ", " trabajo ", " cuando ", " beneficios "),
    "French": (" quel ", " quelle ", " politique ", " travail ", " comment ", " quand ", " avec "),
    "Portuguese": (" que ", " para ", " como ", " politica ", " trabalho ", " quando ", " empresa "),
    "German": (" und ", " nicht ", " richtlinie ", " arbeit ", " mit ", " wie ", " unternehmen "),
    "Italian": (" che ", " politica ", " lavoro ", " azienda ", " come ", " quando ", " con "),
}


def detect_document_language(text: str) -> str:
    sample = f" {text.strip().lower()} "
    if not sample.strip():
        return "Unknown"

    if _DEVANAGARI.search(text):
        return "Hindi"
    if _BENGALI.search(text):
        return "Bengali"
    if _TAMIL.search(text):
        return "Tamil"
    if _TELUGU.search(text):
        return "Telugu"
    if _GUJARATI.search(text):
        return "Gujarati"
    if _ARABIC.search(text):
        return "Arabic"
    if _CYRILLIC.search(text):
        return "Russian"
    if _HIRAGANA_KATAKANA.search(text):
        return "Japanese"
    if _CJK.search(text):
        return "Chinese"

    scores = {
        language: sum(sample.count(marker) for marker in markers)
        for language, markers in _LANGUAGE_MARKERS.items()
    }
    best_language = max(scores, key=scores.get)
    if scores[best_language] >= 2:
        return best_language

    ascii_letters = sum(1 for char in text if char.isalpha() and ord(char) < 128)
    total_letters = sum(1 for char in text if char.isalpha())
    if total_letters and ascii_letters / max(total_letters, 1) > 0.85:
        return "English"

    return "Unknown"
