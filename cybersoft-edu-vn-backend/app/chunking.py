from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Chunk:
    chunk_id: str
    index: int
    text: str


def chunk_text(document_id: str, text: str, chunk_size: int, overlap: int) -> list[Chunk]:
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        pieces = _split_long_text(paragraph, chunk_size)
        for piece in pieces:
            candidate = f"{current}\n\n{piece}".strip() if current else piece
            if current and len(candidate) > chunk_size:
                chunks.append(current)
                prefix = current[-overlap:] if overlap else ""
                current = f"{prefix}\n{piece}".strip()
            else:
                current = candidate
    if current:
        chunks.append(current)

    return [
        Chunk(chunk_id=f"{document_id}:chunk:{index:04d}", index=index, text=value)
        for index, value in enumerate(chunks, 1)
    ]


def _split_long_text(text: str, chunk_size: int) -> list[str]:
    if len(text) <= chunk_size:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    pieces: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > chunk_size:
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(sentence[i : i + chunk_size] for i in range(0, len(sentence), chunk_size))
            continue
        candidate = f"{current} {sentence}".strip()
        if current and len(candidate) > chunk_size:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces
