from __future__ import annotations

import re
from collections import Counter

from app.services.ingestion.language_detection import detect_document_language
from app.services.retrieval.types import RetrievedChunk


_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_BENGALI = re.compile(r"[\u0980-\u09FF]")
_TAMIL = re.compile(r"[\u0B80-\u0BFF]")
_ARABIC = re.compile(r"[\u0600-\u06FF]")

_SPANISH_MARKERS = (" que ", " para ", " como ", " politica ", " trabajo ", " donde ", " cuando ", " por ")
_FRENCH_MARKERS = (" quel ", " quelle ", " politique ", " travail ", " comment ", " quand ", " ou ", " pour ")
_GREETING_PATTERNS = {
    "hi",
    "hello",
    "hey",
    "hy",
    "hola",
    "namaste",
    "salaam",
    "bonjour",
}
_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did", "who", "what", "when", "where",
    "why", "how", "from", "for", "and", "or", "to", "of", "in", "on", "at", "about", "tell", "me",
    "mr", "mrs", "ms", "sir", "please",
}
_IDENTITY_PREFIX = re.compile(r"^(who\s+is|who's|who\s+was)\s+", re.IGNORECASE)
_SECTION_PREFIX = re.compile(r"^(?:\d+(?:\.\d+)*\s+)+")
_NAMED_SECTION_IN_QUESTION = re.compile(r"\b(milestone\s+\d+|section\s+\d+(?:\.\d+)*)\b", re.IGNORECASE)
_PROBLEM_QUESTION_TERMS = ("problem", "problems", "issue", "issues", "challenge", "challenges", "pain point", "pain points")
_PROBLEM_CATEGORY_PATTERN = re.compile(
    r"(?:\d+\.\d+\s+)?([A-Z][A-Za-z()/ -]{3,80}?(?:Issues|Challenges|Tracking|Concern))"
)
_EDUCATION_QUESTION_TERMS = ("education", "educational", "qualification", "qualifications", "study", "studies", "degree")


def detect_question_language(text: str) -> str:
    lowered = f" {text.lower()} "
    if _DEVANAGARI.search(text):
        return "Hindi"
    if _BENGALI.search(text):
        return "Bengali"
    if _TAMIL.search(text):
        return "Tamil"
    if _ARABIC.search(text):
        return "Arabic"
    if any(marker in lowered for marker in _SPANISH_MARKERS):
        return "Spanish"
    if any(marker in lowered for marker in _FRENCH_MARKERS):
        return "French"
    detected = detect_document_language(text)
    return detected if detected != "Unknown" else "English"


def resolve_answer_language(selected_language: str, question: str) -> str:
    if selected_language == "Same as user":
        return detect_question_language(question)
    return selected_language or "English"


def is_greeting_only(text: str) -> bool:
    normalized = re.sub(r"[^a-zA-Z\u0600-\u06FF\u0900-\u097F\u0980-\u09FF\u0B80-\u0BFF\s]", " ", text.lower())
    words = [word for word in normalized.split() if word]
    return bool(words) and len(words) <= 2 and all(word in _GREETING_PATTERNS for word in words)


def greeting_message(answer_language: str, source_name: str) -> str:
    templates = {
        "English": f"Hi! Ask me something specific from {source_name}, and I'll answer from that source.",
        "Hindi": f"नमस्ते! {source_name} से कोई specific सवाल पूछिए, मैं उसी source के आधार पर जवाब दूंगा।",
        "Spanish": f"Hola. Hazme una pregunta especifica sobre {source_name} y respondere usando esa fuente.",
        "French": f"Bonjour. Pose-moi une question precise sur {source_name} et je repondrai a partir de cette source.",
        "Tamil": f"வணக்கம். {source_name} பற்றிய குறிப்பான கேள்வியை கேளுங்கள்; அதே source-ஐ வைத்து பதில் தருகிறேன்.",
        "Bengali": f"হ্যালো। {source_name} থেকে নির্দিষ্ট প্রশ্ন করুন, আমি ওই source-এর ভিত্তিতেই উত্তর দেব।",
        "Arabic": f"مرحبا. اسالني سؤالا محددا من {source_name} وساجيب اعتمادا على هذا المصدر.",
    }
    return templates.get(answer_language, templates["English"])


def no_answer_message(answer_language: str) -> str:
    templates = {
        "English": "The uploaded data does not contain that information.",
        "Hindi": "अपलोड किए गए डेटा में यह जानकारी नहीं है।",
        "Spanish": "Los datos cargados no contienen esa informacion.",
        "French": "Les donnees televersees ne contiennent pas cette information.",
        "Tamil": "பதிவேற்றப்பட்ட தரவில் அந்த தகவல் இல்லை.",
        "Bengali": "আপলোড করা ডেটায় এই তথ্য নেই।",
        "Arabic": "البيانات المرفوعة لا تحتوي على هذه المعلومة.",
    }
    return templates.get(answer_language, templates["English"])


def _split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    normalized = re.sub(r"(?<!^)(?=\bMilestone\s+\d+\b)", ". ", normalized)
    normalized = re.sub(r"(?<!^)(?=\bSection\s+\d+(?:\.\d+)*\b)", ". ", normalized)
    normalized = re.sub(r"(?<!^)(?=\b\d+\.\d+\s+(?:Summary|Scope|Overview)\b)", ". ", normalized)
    parts = re.split(r"(?<=[.!?])\s+|\s+\*\s+|\s+-\s+", normalized)
    sentences = [part.strip(" -\n\t") for part in parts if part.strip(" -\n\t")]
    return sentences


def _normalize_fact_text(text: str) -> str:
    normalized = text.replace("●", ", ").replace("❖", "").replace("•", ", ")
    normalized = normalized.replace("–", "-").replace("—", "-")
    normalized = re.sub(r"\s+", " ", normalized).strip(" ,.-\n\t")
    normalized = _SECTION_PREFIX.sub("", normalized)
    normalized = re.sub(r"\s+,", ",", normalized)
    normalized = re.sub(r",\s*,+", ", ", normalized)
    normalized = normalized.replace("including:,", "including")
    if re.search(r"[a-z],?\s+[A-Z][a-zA-Z]+$", normalized):
        normalized = re.sub(r"\s+[A-Z][a-zA-Z]+$", "", normalized).rstrip(" ,")
    return normalized.strip()


def _question_keywords(question: str) -> list[str]:
    words = re.findall(r"[A-Za-z\u0600-\u06FF\u0900-\u097F\u0980-\u09FF\u0B80-\u0BFF]+", question.lower())
    return [word for word in words if len(word) > 2 and word not in _STOPWORDS]


def _score_sentence(sentence: str, keywords: list[str]) -> float:
    lowered = sentence.lower()
    counts = Counter(re.findall(r"[a-zA-Z\u0600-\u06FF\u0900-\u097F\u0980-\u09FF\u0B80-\u0BFF]+", lowered))
    overlap = sum(counts.get(keyword, 0) for keyword in keywords)
    if overlap == 0:
        return 0.0
    return overlap / max(len(sentence.split()), 1)


def _select_supporting_sentences(question: str, chunks: list[RetrievedChunk]) -> list[str]:
    keywords = _question_keywords(question)
    ranked: list[tuple[float, str]] = []
    for chunk in chunks[:3]:
        for sentence in _split_sentences(chunk.text):
            score = _score_sentence(sentence, keywords)
            if score > 0:
                ranked.append((score + chunk.score * 0.05, sentence))

    if not ranked and chunks:
        fallback_sentences = _split_sentences(chunks[0].text)
        return fallback_sentences[:2]

    ranked.sort(key=lambda item: item[0], reverse=True)
    chosen: list[str] = []
    for _, sentence in ranked:
        if sentence not in chosen:
            chosen.append(sentence)
        if len(chosen) == 2:
            break
    return chosen


def _extract_identity_entity(question: str) -> str:
    cleaned = _IDENTITY_PREFIX.sub("", question.strip()).strip(" ?.!")
    return cleaned


def _entity_variants(entity: str) -> list[str]:
    words = [word for word in re.findall(r"[A-Za-z]+", entity) if word.lower() not in {"mr", "mrs", "ms", "miss"}]
    variants: list[str] = []
    if words:
        variants.append(" ".join(words).lower())
        variants.extend(word.lower() for word in words)
    deduped: list[str] = []
    for variant in variants:
        if variant and variant not in deduped:
            deduped.append(variant)
    return deduped


def _extract_identity_fact(question: str, chunks: list[RetrievedChunk]) -> str | None:
    entity = _extract_identity_entity(question)
    if not entity:
        return None
    variants = _entity_variants(entity)

    for chunk in chunks[:3]:
        normalized_chunk = _normalize_fact_text(chunk.text)
        lowered = normalized_chunk.lower()
        for variant in variants:
            if variant not in lowered:
                continue
            for pivot in (f"{variant} is", f"{variant} was"):
                index = lowered.find(pivot)
                if index == -1:
                    continue
                snippet = normalized_chunk[index:]
                snippet = re.split(r"(?<=\.)\s+", snippet, maxsplit=1)[0]
                snippet = re.split(r"\s+(?=Since\b|\bAlthough\b|\bHowever\b)", snippet, maxsplit=1)[0]
                snippet = _normalize_fact_text(snippet)
                if snippet and not snippet.endswith("."):
                    snippet = f"{snippet}."
                if snippet:
                    return snippet

    for chunk in chunks[:3]:
        normalized_chunk = _normalize_fact_text(chunk.text)
        lowered = normalized_chunk.lower()
        for variant in variants:
            if variant not in lowered:
                continue
            for pivot in (f"{variant}:",):
                index = lowered.find(pivot)
                if index != -1:
                    snippet = normalized_chunk[index:]
                    break
            else:
                index = lowered.find(variant)
                snippet = normalized_chunk[index:] if index != -1 else normalized_chunk

            snippet = re.split(r"(?<=\.)\s+", snippet, maxsplit=1)[0]
            snippet = re.split(r"\s+(?=Since\b|\bAlthough\b|\bHowever\b)", snippet, maxsplit=1)[0]
            snippet = _normalize_fact_text(snippet)
            if snippet and not snippet.endswith("."):
                snippet = f"{snippet}."
            return snippet
    return None


def _extract_profile_summary(question: str, chunks: list[RetrievedChunk]) -> str | None:
    entity = _extract_identity_entity(question)
    if not entity:
        return None
    entity_words = [word for word in re.findall(r"[A-Za-z]+", entity) if word.lower() not in {"mr", "mrs", "ms", "miss"}]
    if not entity_words:
        return None

    for chunk in chunks[:3]:
        normalized = _normalize_fact_text(chunk.text)
        lowered = normalized.lower()
        if not all(word.lower() in lowered for word in entity_words):
            continue

        profile_patterns = [
            re.compile(rf"({' '.join(entity_words)})\s+([A-Za-z& /.-]+?)\s+(B\.?S\.?|M\.?S\.?|B\.?Tech|M\.?Tech|Ph\.?D)\.?\s+([A-Za-z .&-]+)", re.IGNORECASE),
            re.compile(rf"({' '.join(entity_words)})\s+([A-Za-z& /.-]+?)\s+Indian Institute of Technology Madras", re.IGNORECASE),
        ]
        for pattern in profile_patterns:
            match = pattern.search(normalized)
            if match:
                if len(match.groups()) >= 4:
                    program = _normalize_fact_text(match.group(2))
                    degree = _normalize_fact_text(match.group(3))
                    institute = _normalize_fact_text(match.group(4)).replace("Indian Institute of Technology Madras", "IIT Madras")
                    summary = f"{entity} is a {degree} student in {program} at {institute}."
                    return _normalize_fact_text(summary)
                matched_text = _normalize_fact_text(match.group(0)).replace("Indian Institute of Technology Madras", "IIT Madras")
                summary = f"{entity} is associated with {matched_text.replace(entity, '', 1).strip(' ,')}."
                return _normalize_fact_text(summary)

        compact_words = normalized.split()
        if len(compact_words) >= 12:
            window = " ".join(compact_words[:20])
            if "Indian Institute of Technology Madras" in window or "Data Science" in window:
                summary = f"{entity} is a {window.replace(entity, '').strip(' ,')}."
                summary = summary.replace("Indian Institute of Technology Madras", "IIT Madras")
                summary = summary.replace("B.S.", "B.S. student in")
                summary = summary.replace("student in IIT Madras", "student at IIT Madras")
                return _normalize_fact_text(summary)

    return None


def _is_education_question(question: str) -> bool:
    lowered = question.lower()
    return any(term in lowered for term in _EDUCATION_QUESTION_TERMS)


def _extract_education_summary(question: str, chunks: list[RetrievedChunk]) -> str | None:
    if not _is_education_question(question):
        return None

    for chunk in chunks[:4]:
        normalized = _normalize_fact_text(chunk.text)
        lowered = normalized.lower()
        if "graduation" not in lowered and "intermediate" not in lowered and "matriculation" not in lowered:
            continue

        grad_match = re.search(
            r"Graduation\s+([A-Za-z .&-]+?)\s+([A-Za-z .&-]+?)\s+(\d{4}-Present|\d{4}-\d{2}|\d{4})\s+([0-9.]+)",
            normalized,
            re.IGNORECASE,
        )
        inter_match = re.search(
            r"Intermediate\s+([A-Za-z .&-]+?)\s+([A-Za-z .&-]+?)\s+(\d{4}-\d{2}|\d{4})\s+([0-9.]+%)",
            normalized,
            re.IGNORECASE,
        )
        matric_match = re.search(
            r"Matriculation\s+([A-Za-z .&-]+?)\s+([A-Za-z .&-]+?)\s+(\d{4}-\d{2}|\d{4})\s+([0-9.]+%)",
            normalized,
            re.IGNORECASE,
        )

        parts: list[str] = []
        if grad_match:
            institute = grad_match.group(2).strip().replace("Indian Institute of Technology Madras", "IIT Madras")
            institute = institute.replace("Madras IIT Madras", "IIT Madras")
            year = grad_match.group(3).strip()
            score = grad_match.group(4).strip()
            parts.append(f"Graduation: {institute} ({year}), CPI {score}")
        if inter_match:
            institute = inter_match.group(2).strip()
            year = inter_match.group(3).strip()
            score = inter_match.group(4).strip()
            parts.append(f"Intermediate: {institute} ({year}), {score}")
        if matric_match:
            institute = matric_match.group(2).strip()
            year = matric_match.group(3).strip()
            score = matric_match.group(4).strip()
            parts.append(f"Matriculation: {institute} ({year}), {score}")

        if parts:
            return "Educational qualifications:\n" + "\n".join(f"* {part}" for part in parts)

    return None


def _fallback_summary(question: str, chunks: list[RetrievedChunk]) -> str | None:
    supporting = _select_supporting_sentences(question, chunks)
    if not supporting:
        return None
    cleaned = [_normalize_fact_text(sentence) for sentence in supporting]
    cleaned = [sentence for sentence in cleaned if sentence]
    if not cleaned:
        return None
    body = " ".join(cleaned[:2]).strip()
    if body and not body.endswith("."):
        body = f"{body}."
    return body


def _is_problem_question(question: str) -> bool:
    lowered = question.lower()
    return any(term in lowered for term in _PROBLEM_QUESTION_TERMS) or ("faced by" in lowered and "store" in lowered)


def _extract_problem_summary(question: str, chunks: list[RetrievedChunk]) -> str | None:
    if not _is_problem_question(question):
        return None

    categories: list[str] = []
    for chunk in chunks[:5]:
        normalized = _normalize_fact_text(chunk.text)
        for match in _PROBLEM_CATEGORY_PATTERN.finditer(normalized):
            category = _normalize_fact_text(match.group(1))
            if category.startswith("User Stories"):
                continue
            if category not in categories:
                categories.append(category)

    if not categories:
        return None

    friendly: list[str] = []
    for category in categories[:6]:
        cleaned = category.strip()
        special_labels = {
            "Financial Visibility Issues": "financial visibility issues",
            "Inventory Management Challenges": "inventory management challenges",
            "Udhaari/Debt (Credit) Issues": "udhaari/credit issues",
            "Milk Subscription Tracking": "milk subscription tracking issues",
            "Cash Flow and Expense Tracking": "cash flow and expense tracking issues",
            "Employee Accountability (Future Concern)": "future employee accountability issues",
        }
        if cleaned in special_labels:
            friendly.append(special_labels[cleaned])
            continue
        cleaned = cleaned.replace("Issues", "issues")
        cleaned = cleaned.replace("Challenges", "challenges")
        cleaned = cleaned.replace("Tracking", "tracking issues")
        cleaned = cleaned.replace("Concern", "concern")
        cleaned = cleaned.replace("(Future", "(future")
        friendly.append(cleaned)

    if len(friendly) == 1:
        joined = friendly[0]
    elif len(friendly) == 2:
        joined = f"{friendly[0]} and {friendly[1]}"
    else:
        joined = ", ".join(friendly[:-1]) + f", and {friendly[-1]}"

    if "user stor" in question.lower():
        return (
            "the store's main pain points reflected in the user stories are "
            f"{joined}. These are the operational problems the system is trying to solve."
        )
    return f"the store's main problems are {joined}."


def _extract_named_section_summary(question: str, chunks: list[RetrievedChunk]) -> str | None:
    match = _NAMED_SECTION_IN_QUESTION.search(question)
    if not match:
        return None
    target = match.group(1).lower()
    preferred_verbs = ("is", "was", "established", "delivered", "defined", "focused", "covered", "introduced")
    best_sentence: str | None = None

    for chunk in chunks[:4]:
        for sentence in _split_sentences(chunk.text):
            cleaned = _normalize_fact_text(sentence)
            lowered = cleaned.lower()
            if target not in lowered:
                continue
            if any(f"{target} {verb}" in lowered for verb in preferred_verbs):
                return cleaned if cleaned.endswith(".") else f"{cleaned}."
            if best_sentence is None and len(cleaned.split()) > 6:
                best_sentence = cleaned

    if best_sentence:
        return best_sentence if best_sentence.endswith(".") else f"{best_sentence}."
    return None


def has_reliable_support(question: str, chunks: list[RetrievedChunk]) -> bool:
    if not chunks:
        return False

    top_score = chunks[0].score
    supporting_count = sum(1 for chunk in chunks[:3] if chunk.score >= 0.45)

    if _extract_identity_fact(question, chunks):
        return True
    if _extract_profile_summary(question, chunks):
        return True
    if _extract_education_summary(question, chunks):
        return True
    if _extract_named_section_summary(question, chunks):
        return True
    if _extract_problem_summary(question, chunks):
        return True

    if top_score >= 0.58:
        return True
    if top_score >= 0.46 and supporting_count >= 2:
        return True
    return False


def clean_answer_text(answer: str) -> str:
    answer = answer.replace("\r\n", "\n").strip()
    answer = re.sub(r"[ \t]+", " ", answer)
    answer = re.sub(r"\n{3,}", "\n\n", answer)
    answer = re.sub(r"^(Based on the provided context|According to the provided context),?\s*", "", answer, flags=re.IGNORECASE)

    if "\n*" in answer or answer.startswith("*") or "\n-" in answer or answer.startswith("-"):
        return answer.strip()

    sentence_parts = re.split(r"(?<=[.!?])\s+", answer)
    compact = " ".join(part.strip() for part in sentence_parts if part.strip())
    if len(sentence_parts) > 4:
        compact = " ".join(sentence_parts[:4]).strip()
    return compact


def deterministic_grounded_answer(question: str, answer_language: str, chunks: list[RetrievedChunk]) -> str | None:
    if answer_language != "English":
        return None

    question_lower = question.strip().lower()
    identity_question = question_lower.startswith(("who ", "who's", "who is", "who was"))

    if identity_question:
        body = _extract_profile_summary(question, chunks) or _extract_identity_fact(question, chunks)
        if body:
            return body

    if _is_education_question(question):
        body = _extract_education_summary(question, chunks)
        if body:
            return body

    if _is_problem_question(question):
        body = _extract_problem_summary(question, chunks)
        if body:
            return f"According to the selected source, {body}" if answer_language == "English" else body

    section_body = _extract_named_section_summary(question, chunks)
    if section_body:
        return f"According to the selected source, {section_body}" if answer_language == "English" else section_body

    return None


def placeholder_grounded_answer(answer_language: str, question: str, chunks: list[RetrievedChunk]) -> str:
    question_lower = question.strip().lower()
    identity_question = question_lower.startswith(("who ", "who's", "who is", "who was"))
    if identity_question:
        body = _extract_identity_fact(question, chunks) or _extract_profile_summary(question, chunks)
    else:
        body = (
            _extract_education_summary(question, chunks)
            or _extract_profile_summary(question, chunks)
            or
            _extract_problem_summary(question, chunks)
            or _extract_named_section_summary(question, chunks)
            or _fallback_summary(question, chunks)
        )
    if not body:
        body = _fallback_summary(question, chunks)
    if not body:
        return no_answer_message(answer_language)

    if answer_language == "English":
        if identity_question:
            return f"According to the selected source, {body} That is what the document says about them."
        if "\n*" in body:
            return body
        return f"According to the selected source, {body}"

    templates = {
        "Hindi": f"चुने गए source के अनुसार, {body}",
        "Spanish": f"Segun la fuente seleccionada, {body}",
        "French": f"D'apres la source selectionnee, {body}",
        "Tamil": f"தேர்ந்தெடுக்கப்பட்ட source அடிப்படையில், {body}",
        "Bengali": f"নির্বাচিত source অনুযায়ী, {body}",
        "Arabic": f"استنادا الى المصدر المحدد، {body}",
    }
    return templates.get(answer_language, f"According to the selected source, {body}")
