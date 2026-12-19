from __future__ import annotations

import io
import logging
from pathlib import Path

import pandas as pd
import pdfplumber
from bs4 import BeautifulSoup
from docx import Document

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".csv", ".xlsx", ".html", ".htm"}


class UnreadableDocumentError(Exception):
    """The file has a supported extension but its content could not be parsed."""


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type: {suffix or '(none)'}. Supported: {supported}")

    try:
        text = _parse(suffix, content)
    except Exception as exc:  # parsers raise many unrelated exception types for corrupt input
        logger.info("Could not parse %s upload: %s", suffix, exc)
        raise UnreadableDocumentError(
            f"Could not read the {suffix} file; it may be corrupt or password-protected"
        ) from exc

    cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if not cleaned:
        raise ValueError("The document contains no extractable text")
    return cleaned


def _parse(suffix: str, content: bytes) -> str:
    stream = io.BytesIO(content)
    if suffix == ".pdf":
        with pdfplumber.open(stream) as pdf:
            return "\n\n".join(page.extract_text() or "" for page in pdf.pages)
    if suffix == ".docx":
        document = Document(stream)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(paragraphs)
    if suffix == ".csv":
        return pd.read_csv(stream).to_csv(index=False)
    if suffix == ".xlsx":
        sheets = pd.read_excel(stream, sheet_name=None)
        return "\n\n".join(f"Sheet: {name}\n{frame.to_csv(index=False)}" for name, frame in sheets.items())
    decoded = content.decode("utf-8-sig", errors="replace")
    if suffix in {".html", ".htm"}:
        soup = BeautifulSoup(decoded, "html.parser")
        for element in soup(["script", "style", "noscript"]):
            element.decompose()
        return soup.get_text("\n")
    return decoded
