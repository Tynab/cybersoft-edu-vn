from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import pdfplumber
from bs4 import BeautifulSoup
from docx import Document

SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx", ".csv", ".xlsx", ".html", ".htm"}


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix or '(none)'}")

    stream = io.BytesIO(content)
    if suffix == ".pdf":
        with pdfplumber.open(stream) as pdf:
            text = "\n\n".join(page.extract_text() or "" for page in pdf.pages)
    elif suffix == ".docx":
        document = Document(stream)
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    elif suffix == ".csv":
        text = pd.read_csv(stream).to_csv(index=False)
    elif suffix == ".xlsx":
        sheets = pd.read_excel(stream, sheet_name=None)
        text = "\n\n".join(f"Sheet: {name}\n{frame.to_csv(index=False)}" for name, frame in sheets.items())
    else:
        decoded = content.decode("utf-8", errors="replace")
        text = BeautifulSoup(decoded, "html.parser").get_text("\n") if suffix in {".html", ".htm"} else decoded

    cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if not cleaned:
        raise ValueError("The document contains no extractable text")
    return cleaned
