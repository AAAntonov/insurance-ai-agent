import re
from pathlib import Path

from app.retrieval.exceptions import PdfNoTextError, UnsupportedFileFormatError
from app.retrieval.readers.base import ExtractedDocument, ExtractedPage


def _heuristics(text: str) -> tuple[str | None, str | None]:
    article = None
    paragraph = None
    m = re.search(r"ст(?:атья|\.)?\s*(\d+(?:\.\d+)*)", text, re.I)
    if m:
        article = m.group(1)
    m = re.search(r"п(?:ункт|\.)?\s*(\d+(?:\.\d+)*)", text, re.I)
    if m:
        paragraph = m.group(1)
    return article, paragraph


def read_text_file(path: Path) -> ExtractedDocument:
    text = path.read_text(encoding="utf-8")
    pages: list[ExtractedPage] = []
    for block in re.split(r"\n{2,}", text):
        block = block.strip()
        if not block:
            continue
        article, paragraph = _heuristics(block)
        pages.append(ExtractedPage(page=None, text=block, article=article, paragraph=paragraph))
    return ExtractedDocument(pages=pages, warnings=[])


def read_markdown_file(path: Path) -> ExtractedDocument:
    text = path.read_text(encoding="utf-8")
    pages: list[ExtractedPage] = []
    current_section = None
    for line in text.splitlines():
        if line.startswith("#"):
            current_section = line.lstrip("#").strip()
            continue
        if not line.strip():
            continue
        article, paragraph = _heuristics(line)
        pages.append(
            ExtractedPage(page=None, text=line.strip(), section=current_section, article=article, paragraph=paragraph)
        )
    return ExtractedDocument(pages=pages, warnings=[])


def read_pdf_file(path: Path) -> ExtractedDocument:
    try:
        import fitz
    except ImportError as exc:
        raise UnsupportedFileFormatError("PyMuPDF не установлен") from exc

    doc = fitz.open(path)
    pages: list[ExtractedPage] = []
    warnings: list[str] = []
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if not text:
            continue
        article, paragraph = _heuristics(text)
        pages.append(ExtractedPage(page=i, text=text, article=article, paragraph=paragraph))
    if not pages:
        raise PdfNoTextError(f"PDF не содержит извлекаемого текста: {path}")
    return ExtractedDocument(pages=pages, warnings=warnings)


def read_docx_file(path: Path) -> ExtractedDocument:
    try:
        from docx import Document
    except ImportError as exc:
        raise UnsupportedFileFormatError("python-docx не установлен") from exc

    doc = Document(str(path))
    pages: list[ExtractedPage] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        article, paragraph = _heuristics(text)
        pages.append(ExtractedPage(page=None, text=text, article=article, paragraph=paragraph))
    return ExtractedDocument(pages=pages, warnings=[])


def read_document(path: Path, file_type: str) -> ExtractedDocument:
    ft = file_type.lower().lstrip(".")
    if ft in {"txt"}:
        return read_text_file(path)
    if ft in {"md", "markdown"}:
        return read_markdown_file(path)
    if ft == "pdf":
        return read_pdf_file(path)
    if ft in {"docx"}:
        return read_docx_file(path)
    raise UnsupportedFileFormatError(f"Неподдерживаемый формат: {file_type}")
