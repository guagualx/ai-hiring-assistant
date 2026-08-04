"""OCR 预留接口。

后续接入 OCR 引擎（如 PaddleOCR / Tesseract）时，只需实现
``extract_text_with_ocr`` 函数，其余代码无需改动。
"""


class OCRError(RuntimeError):
    pass


def extract_text_with_ocr(pdf_path: str) -> str:
    """从扫描版 PDF 提取文本（当前未启用）。"""
    raise OCRError("扫描件暂不支持：OCR 功能尚未启用，请上传文本型 PDF")
