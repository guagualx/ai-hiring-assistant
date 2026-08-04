import fitz
import pytest

from app.services.pdf_extractor import PDFExtractError, extract_pdf_text


def test_extract_text_pdf(tmp_path):
    pdf_path = tmp_path / "resume.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "张三 Java 后端工程师", fontname="china-s")
    doc.save(str(pdf_path))
    doc.close()
    assert "张三" in extract_pdf_text(str(pdf_path))


def test_extract_blank_pdf_raises_scan_error(tmp_path):
    pdf_path = tmp_path / "scan.pdf"
    doc = fitz.open()
    doc.new_page()  # 空白页，模拟扫描件
    doc.save(str(pdf_path))
    doc.close()
    with pytest.raises(PDFExtractError, match="扫描件"):
        extract_pdf_text(str(pdf_path))
