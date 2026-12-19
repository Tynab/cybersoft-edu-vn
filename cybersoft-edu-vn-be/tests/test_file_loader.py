import io

import pandas as pd
import pytest
from docx import Document

from app.file_loader import UnreadableDocumentError, extract_text


def _minimal_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return output.getvalue()


def test_extracts_plain_text_and_markdown_with_bom() -> None:
    assert extract_text("a.txt", "\ufeffXin chào  \n\n".encode()) == "Xin chào"
    assert extract_text("README.MD", b"# Title\nBody") == "# Title\nBody"


def test_extracts_html_without_scripts_or_styles() -> None:
    html = b"<html><head><style>p{}</style><script>alert(1)</script></head><body><p>Hello</p></body></html>"

    text = extract_text("page.html", html)

    assert "Hello" in text
    assert "alert" not in text
    assert "p{}" not in text


def test_extracts_csv_and_xlsx() -> None:
    frame = pd.DataFrame({"course": ["Java"], "months": [6.5]})
    workbook = io.BytesIO()
    frame.to_excel(workbook, index=False, sheet_name="Courses")

    assert extract_text("a.csv", b"course,months\nJava,6.5\n") == "course,months\nJava,6.5"
    assert extract_text("a.xlsx", workbook.getvalue()) == "Sheet: Courses\ncourse,months\nJava,6.5"


def test_extracts_docx_paragraphs_and_tables() -> None:
    document = Document()
    document.add_paragraph("Khóa học Java")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Spring"
    table.cell(0, 1).text = "Docker"
    buffer = io.BytesIO()
    document.save(buffer)

    text = extract_text("a.docx", buffer.getvalue())

    assert "Khóa học Java" in text
    assert "Spring | Docker" in text


def test_extracts_pdf_text() -> None:
    assert "Graph RAG" in extract_text("a.pdf", _minimal_pdf("Graph RAG"))


def test_rejects_unsupported_empty_and_corrupt_files() -> None:
    with pytest.raises(ValueError, match="Unsupported file type: .exe"):
        extract_text("a.exe", b"MZ")
    with pytest.raises(ValueError, match="Unsupported file type: \\(none\\)"):
        extract_text("Makefile", b"all:")
    with pytest.raises(ValueError, match="no extractable text"):
        extract_text("a.txt", b"  \n ")
    with pytest.raises(UnreadableDocumentError):
        extract_text("a.docx", b"not a zip")
    with pytest.raises(UnreadableDocumentError):
        extract_text("a.xlsx", b"not a zip")


def test_csv_keeps_text_values_and_handles_utf16_and_cp1258() -> None:
    csv = "phone,price,note\n0901234567,1.50,NA\n"

    assert extract_text("a.csv", csv.encode()) == "phone,price,note\n0901234567,1.50,NA"
    assert extract_text("a.csv", csv.encode("utf-16")) == "phone,price,note\n0901234567,1.50,NA"
    assert extract_text("a.txt", "Đơn và Ưu".encode("cp1258")) == "Đơn và Ưu"


def test_xlsx_keeps_leading_zeros() -> None:
    workbook = io.BytesIO()
    pd.DataFrame({"phone": ["0901234567"]}).to_excel(workbook, index=False, sheet_name="S")

    assert "0901234567" in extract_text("a.xlsx", workbook.getvalue())


def test_rejects_zip_bombs_before_parsing() -> None:
    import zipfile

    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * (20 * 1024 * 1024))

    with pytest.raises(UnreadableDocumentError, match="expands to"):
        extract_text("a.docx", bomb.getvalue())


def test_rejects_pdfs_with_too_many_pages(monkeypatch) -> None:
    monkeypatch.setattr("app.file_loader.MAX_PDF_PAGES", 0)

    with pytest.raises(UnreadableDocumentError, match="more than 0 pages"):
        extract_text("a.pdf", _minimal_pdf("x"))
