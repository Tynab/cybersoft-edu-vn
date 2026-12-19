from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path

import pandas as pd
import pdfplumber
from bs4 import BeautifulSoup
from docx import Document

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".csv", ".xlsx", ".html", ".htm"}
ZIP_FORMATS = {".docx", ".xlsx"}
# docx/xlsx are zip archives: refuse ones that would inflate far beyond their upload size.
MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
MAX_PDF_PAGES = 500
# Tried in order for text files; cp1258 covers Vietnamese files saved by older Windows tools.
TEXT_ENCODINGS = ("utf-8-sig", "cp1258")


class UnreadableDocumentError(Exception):
    """The file has a supported extension but its content could not be parsed."""


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Unsupported file type: {suffix or '(none)'}. Supported: {supported}")

    if suffix in ZIP_FORMATS:
        _check_zip_size(suffix, content)
    try:
        text = _parse(suffix, content)
    except UnreadableDocumentError:
        raise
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
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise UnreadableDocumentError(f"The PDF has more than {MAX_PDF_PAGES} pages; split it first")
            return "\n\n".join(page.extract_text() or "" for page in pdf.pages)
    if suffix == ".docx":
        document = Document(stream)
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(paragraphs)
    # Read every cell as text: keeps leading zeros (phone numbers, codes) and values such as "NA".
    if suffix == ".csv":
        frame = pd.read_csv(io.StringIO(decode_text(content)), dtype=str, keep_default_na=False)
        return frame.to_csv(index=False)
    if suffix == ".xlsx":
        sheets = pd.read_excel(stream, sheet_name=None, dtype=str, keep_default_na=False)
        return "\n\n".join(f"Sheet: {name}\n{frame.to_csv(index=False)}" for name, frame in sheets.items())
    decoded = decode_text(content)
    if suffix in {".html", ".htm"}:
        soup = BeautifulSoup(decoded, "html.parser")
        for element in soup(["script", "style", "noscript"]):
            element.decompose()
        return soup.get_text("\n")
    return decoded


def decode_text(content: bytes) -> str:
    """Decode an uploaded text file, honouring UTF-16 byte order marks (common in Excel CSV exports)."""
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    for encoding in TEXT_ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _check_zip_size(suffix: str, content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            uncompressed = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        message = f"Could not read the {suffix} file; it may be corrupt or password-protected"
        raise UnreadableDocumentError(message) from exc
    if uncompressed > MAX_UNCOMPRESSED_BYTES or uncompressed > max(len(content), 1) * MAX_COMPRESSION_RATIO:
        raise UnreadableDocumentError(f"The {suffix} file expands to {uncompressed:,} bytes, which is too large")
