import fitz  # PyMuPDF


class PDFExtractError(RuntimeError):
    pass


def extract_pdf_text(pdf_path: str) -> str:
    """提取 PDF 全部页面文本；空文本（如扫描件）抛出明确错误。"""
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:  # noqa: BLE001
        raise PDFExtractError(f"无法打开 PDF 文件：{exc}") from exc
    try:
        pages = [page.get_text("text") for page in doc]
    finally:
        doc.close()
    text = "\n".join(pages).strip()
    if not text:
        try:
            from app.services import ocr

            text = ocr.extract_text_with_ocr(pdf_path)
        except Exception as exc:  # noqa: BLE001
            raise PDFExtractError(str(exc)) from exc
    if not text.strip():
        raise PDFExtractError("无法提取文本，疑似扫描件或空白 PDF")
    return text
