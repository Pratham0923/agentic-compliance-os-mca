"""Structure-first legal text chunking helpers."""

from __future__ import annotations

import re


_BOUNDARY = re.compile(
    r"(?m)(?=^(?:Section\s+\d+[A-Z]?|Rule\s+\d+[A-Z]?|\d+[A-Z]?\.\s+[A-Z]|"
    r"Provided\s+(?:that|further)|\([0-9a-zA-Z]+\)\s+))")


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def semantic_chunks(text: str, *, max_chars: int = 3600) -> tuple[str, ...]:
    """Prefer legal/paragraph boundaries, joining small fragments deterministically."""
    text = clean_text(text)
    if not text:
        return ()
    sections = [item.strip() for item in _BOUNDARY.split(text) if item.strip()]
    if len(sections) == 1:
        sections = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
    output, current = [], ""
    for section in sections:
        pieces = [section[index:index + max_chars] for index in range(0, len(section), max_chars)]
        for piece in pieces:
            if current and len(current) + len(piece) + 2 > max_chars:
                output.append(current)
                current = ""
            current = f"{current}\n\n{piece}".strip() if current else piece
    if current:
        output.append(current)
    return tuple(output)


def infer_identifier(title: str) -> str | None:
    match = re.search(r"\b(sections?|rules?|form|schedule)\s+([0-9A-Z][0-9A-Z().,/ -]*)", title, re.I)
    return f"{match.group(1).title()} {match.group(2).strip(' -')}" if match else None
