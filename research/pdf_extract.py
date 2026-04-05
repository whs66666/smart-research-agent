"""使用 PyMuPDF 从 PDF 字节提取按页纯文本。"""

from __future__ import annotations

import fitz  # PyMuPDF


def extract_pages_from_pdf_bytes(data: bytes) -> list[str]:
    doc = fitz.open(stream=data, filetype="pdf")
    try:
        pages: list[str] = []
        for i in range(doc.page_count):
            page = doc.load_page(i)
            text = page.get_text("text") or ""
            pages.append(text)
        return pages
    finally:
        doc.close()


def is_pdf_magic(data: bytes) -> bool:
    return len(data) >= 5 and data[:5] == b"%PDF-"
