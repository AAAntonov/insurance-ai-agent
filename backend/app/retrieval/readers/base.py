from dataclasses import dataclass


@dataclass
class ExtractedPage:
    page: int | None
    text: str
    section: str | None = None
    article: str | None = None
    paragraph: str | None = None


@dataclass
class ExtractedDocument:
    pages: list[ExtractedPage]
    warnings: list[str]
