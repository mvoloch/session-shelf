"""Build a small, user-reviewed context note for switching applications."""

import re
import unicodedata


MAX_LABEL = 160
MAX_SUMMARY = 2000
MAX_NEXT_STEP = 1000

_BIDI = {
    "RLE", "LRE", "RLO", "LRO", "PDF", "RLI", "LRI", "FSI", "PDI",
    "LRE", "LRM", "RLM", "ALM",
}
_SECRET_PATTERNS = (
    re.compile(r"\b(?:sk-|github_pat_|AIza)[A-Za-z0-9_-]{12,}"),
    re.compile(r"(?i)\b(?:api[_ -]?key|access[_ -]?token|refresh[_ -]?token|password|passwd|secret)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{8,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
)


def _clean(value, limit):
    if not isinstance(value, str):
        value = ""
    chars = []
    for char in value:
        category = unicodedata.category(char)
        if category in ("Cc","Cf") or unicodedata.bidirectional(char) in _BIDI:
            if char in "\r\n\t":
                chars.append(" ")
            continue
        chars.append(char)
    return re.sub(r"\s+", " ", "".join(chars)).strip()[:limit]


def _contains_credential(text):
    return any(pattern.search(text) for pattern in _SECRET_PATTERNS)


def draft(row: dict, summary: str, next_step: str) -> str:
    """Return plain text containing selected metadata and user-entered notes.

    This function does not access files, clipboard, or other application state.
    """
    if not isinstance(row, dict):
        raise TypeError("row must be a dict")
    title = _clean(row.get("title", ""), MAX_LABEL)
    project = _clean(row.get("project", ""), MAX_LABEL)
    source = _clean(row.get("source", ""), MAX_LABEL)
    summary = _clean(summary, MAX_SUMMARY)
    next_step = _clean(next_step, MAX_NEXT_STEP)
    if _contains_credential("\n".join((title, project, source, summary, next_step))):
        raise ValueError("Possible credential detected; remove it before drafting notes")

    return (
        "Reference notes for switching apps (review before use)\n"
        f"Title: {title or '(untitled)'}\n"
        f"Project: {project or '(unspecified)'}\n"
        f"Source: {source or '(unspecified)'}\n"
        f"Summary: {summary or '(not provided)'}\n"
        f"Next step: {next_step or '(not provided)'}"
    )
