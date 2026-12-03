import re


def preprocess_text(text: str) -> str:
    """
    Clean extracted PDF text before AI evaluation.
    """

    # Remove multiple spaces
    text = re.sub(r"\s+", " ", text)

    # Remove unwanted symbols
    text = re.sub(r"[^\w\s.,!?()\-:]", "", text)

    return text.strip()


_ABSTRACT_START_RE = re.compile(
    r"(?:^|\s|\b)abstract\s*(?:[:.\-\u2013\u2014]+|\b)",
    re.IGNORECASE,
)

# Section boundaries that typically follow an abstract in IEEE / academic papers & proposals
_ABSTRACT_END_RE = re.compile(
    r"(?:"
    r"\b(?:index\s+terms|keywords?|key\s+words?)\s*[:.\-\u2013\u2014]"
    r"|\b(?:Index\s+Terms|INDEX\s+TERMS|Keywords|KEYWORDS|Key\s+Words|KEY\s+WORDS)\b"
    r"|\b(?:I{1,3}|IV|V|1)\s*[.)\-:\u2013\u2014]\s*(?:Introduction|INTRODUCTION|Motivation|Background|Problem\s+Statement|Overview)\b"
    r"|\bINTRODUCTION\b"
    r"|(?:\n|\r\n)\s*(?:i{1,3}|1)?\s*[.)]?\s*(?:introduction|problem\s+statement|objectives|background|motivation)\b"
    r"|\b(?:problem\s+statement|introduction)\s*[:\-\u2013\u2014]"
    r")"
)


def extract_abstract_from_text(text: str, max_chars: int = 1800) -> str:
    """
    Extract only the Abstract section from extracted PDF text, excluding
    leading title, author names, affiliations, and email blocks.
    Returns empty string if no explicit Abstract section is found.
    """
    if not text or not text.strip():
        return ""

    match = _ABSTRACT_START_RE.search(text)
    if not match:
        return ""

    after_heading = text[match.end() :].lstrip(" :.-\u2013\u2014\t\r\n")
    if not after_heading:
        return ""

    # Search for the next major section boundary after at least a short snippet
    end_match = _ABSTRACT_END_RE.search(after_heading)
    if end_match and end_match.start() >= 40:
        abstract_raw = after_heading[: end_match.start()]
    else:
        abstract_raw = after_heading

    cleaned = re.sub(r"\s+", " ", abstract_raw).strip()
    if len(cleaned) <= max_chars:
        return cleaned

    # Trim cleanly at the last sentence boundary within max_chars if possible
    truncated = cleaned[:max_chars]
    last_period = truncated.rfind(". ")
    if last_period >= max_chars // 2:
        return truncated[: last_period + 1].strip()
    return truncated.rstrip() + "..."


_NUMBERED_AUTHOR_RE = re.compile(
    r"(?:^|\s)\d+\s*[.)]\s*"
    r"((?:(?:Dr|Prof|Mr|Ms|Mrs|Er)\.?\s+)?"
    r"[A-Z][a-zA-Z.]*(?:\s+[A-Z][a-zA-Z.]*){1,4}?)"
    r"(?=\s*(?:\(|,|Department\b|Dept\b|School\b|Faculty\b|Institute\b|College\b|University\b|Email\b|E-mail\b|\d+\s*[.)]|$))",
)

_EXPLICIT_AUTHORS_RE = re.compile(
    r"(?:^|\n)\s*authors?\s*[:\-]\s*([^\n]+)",
    re.IGNORECASE,
)


def extract_authors_from_text(text: str) -> list[str]:
    """
    Extract author names from the header region (before Abstract) of a research
    paper or proposal PDF.
    """
    if not text or not text.strip():
        return []

    abs_match = _ABSTRACT_START_RE.search(text)
    header = text[: abs_match.start()] if abs_match else text[:1800]
    header = re.sub(r"\s+", " ", header).strip()
    if not header:
        return []

    authors: list[str] = []

    # Pattern 1: Numbered author entries (e.g. "1. Dr. M. Udhayamoorthi (Corresponding Author)...")
    for m in _NUMBERED_AUTHOR_RE.finditer(header):
        candidate = re.sub(r"\s+", " ", m.group(1)).strip(" ,.;:-")
        if candidate and len(candidate) >= 3 and candidate not in authors:
            authors.append(candidate)

    if authors:
        return authors[:10]

    # Pattern 2: Explicit "Authors: Name1, Name2" line in raw text
    raw_header = text[: abs_match.start()] if abs_match else text[:1800]
    explicit = _EXPLICIT_AUTHORS_RE.search(raw_header)
    if explicit:
        parts = re.split(r"\s*,\s*|\s+and\s+", explicit.group(1))
        for p in parts:
            cand = re.sub(r"\s+", " ", p).strip(" ,.;:-")
            if cand and len(cand) >= 3 and cand not in authors:
                authors.append(cand)
        if authors:
            return authors[:10]

    # Pattern 3: Honorific-prefixed names in header (e.g. "Dr. Jane Smith, Mr. John Doe")
    honorific_re = re.compile(
        r"\b((?:Dr|Prof|Mr|Ms|Mrs|Er)\.?\s+[A-Z][a-zA-Z.]*(?:\s+[A-Z][a-zA-Z.]*){1,3})"
        r"(?=\s*(?:\(|,|Department\b|Dept\b|School\b|College\b|University\b|Email\b|$))"
    )
    for m in honorific_re.finditer(header):
        candidate = re.sub(r"\s+", " ", m.group(1)).strip(" ,.;:-")
        if candidate and candidate not in authors:
            authors.append(candidate)

    return authors[:10]
