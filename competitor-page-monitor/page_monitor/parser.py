from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Iterable

DEFAULT_HEADING_TAGS = ("h1", "h2", "h3")
IGNORED_TAGS = frozenset({"script", "style", "noscript"})


@dataclass(frozen=True)
class Heading:
    level: str
    text: str

    def to_dict(self) -> dict[str, str]:
        return {"level": self.level, "text": self.text}

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> "Heading":
        return cls(level=data["level"], text=data["text"])


@dataclass(frozen=True)
class ParsedPage:
    title: str
    headings: list[Heading]


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


class _PageHTMLParser(HTMLParser):
    def __init__(self, heading_tags: Iterable[str] = DEFAULT_HEADING_TAGS) -> None:
        super().__init__(convert_charrefs=True)
        self._heading_tags = frozenset(tag.lower() for tag in heading_tags)
        self._in_title = False
        self._title_parts: list[str] = []
        self._title: str | None = None
        self._current_heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._ignored_depth = 0
        self.headings: list[Heading] = []

    @property
    def title(self) -> str:
        return self._title or ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in IGNORED_TAGS:
            self._ignored_depth += 1
            return
        if self._ignored_depth > 0:
            return
        if tag == "title" and self._title is None:
            self._in_title = True
            self._title_parts = []
        elif tag in self._heading_tags and self._current_heading_tag is None:
            self._current_heading_tag = tag
            self._heading_parts = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in IGNORED_TAGS:
            if self._ignored_depth > 0:
                self._ignored_depth -= 1
            return
        if self._ignored_depth > 0:
            return
        if tag == "title" and self._in_title:
            self._in_title = False
            normalized = _normalize_whitespace("".join(self._title_parts))
            if normalized:
                self._title = normalized
            self._title_parts = []
        elif tag == self._current_heading_tag:
            normalized = _normalize_whitespace("".join(self._heading_parts))
            if normalized:
                self.headings.append(Heading(level=tag, text=normalized))
            self._current_heading_tag = None
            self._heading_parts = []

    def handle_data(self, data: str) -> None:
        if self._ignored_depth > 0:
            return
        if self._in_title:
            self._title_parts.append(data)
        elif self._current_heading_tag is not None:
            self._heading_parts.append(data)


def parse_html(
    html: str, heading_tags: Iterable[str] = DEFAULT_HEADING_TAGS
) -> ParsedPage:
    """Extract the document title and main headings from an HTML string."""
    parser = _PageHTMLParser(heading_tags=heading_tags)
    parser.feed(html)
    parser.close()
    return ParsedPage(title=parser.title, headings=parser.headings)
