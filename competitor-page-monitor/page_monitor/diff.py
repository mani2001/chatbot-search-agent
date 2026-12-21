from dataclasses import dataclass, field
from difflib import SequenceMatcher
import re
from typing import Literal
import unicodedata

from page_monitor.parser import Heading
from page_monitor.storage import PageSnapshot

PageStatus = Literal["new", "changed", "unchanged", "error"]

_ANSI_ESCAPE_RE = re.compile(
    r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~]|[@-Z\\-_])"
)
_BIDI_CONTROL_CHARS = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
)


def _sanitize_terminal_text(text: str) -> str:
    """Strip ANSI escape sequences, control chars, and bidi overrides before terminal output."""
    cleaned = _ANSI_ESCAPE_RE.sub("", text)
    return "".join(
        ch
        for ch in cleaned
        if unicodedata.category(ch) != "Cc" and ch not in _BIDI_CONTROL_CHARS
    )


@dataclass
class HeadingChange:
    kind: Literal["added", "removed"]
    heading: Heading


@dataclass
class PageDiff:
    url: str
    status: PageStatus
    old_title: str | None = None
    new_title: str | None = None
    heading_changes: list[HeadingChange] = field(default_factory=list)
    heading_count: int = 0
    error: str | None = None

    @property
    def title_changed(self) -> bool:
        return (
            self.status == "changed"
            and self.old_title is not None
            and self.new_title is not None
            and self.old_title != self.new_title
        )


def diff_headings(old: list[Heading], new: list[Heading]) -> list[HeadingChange]:
    """Compute ordered heading additions and removals using SequenceMatcher."""
    old_keys = [(h.level, h.text) for h in old]
    new_keys = [(h.level, h.text) for h in new]
    matcher = SequenceMatcher(None, old_keys, new_keys, autojunk=False)

    changes: list[HeadingChange] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "delete"):
            for heading in old[i1:i2]:
                changes.append(HeadingChange(kind="removed", heading=heading))
        if tag in ("replace", "insert"):
            for heading in new[j1:j2]:
                changes.append(HeadingChange(kind="added", heading=heading))
    return changes


def diff_page(previous: PageSnapshot | None, current: PageSnapshot) -> PageDiff:
    """Compare a previous snapshot against a newly fetched snapshot."""
    if previous is None:
        return PageDiff(
            url=current.url,
            status="new",
            new_title=current.title,
            heading_count=len(current.headings),
        )

    heading_changes = diff_headings(previous.headings, current.headings)
    title_changed = previous.title != current.title

    if not title_changed and not heading_changes:
        return PageDiff(
            url=current.url,
            status="unchanged",
            old_title=previous.title,
            new_title=current.title,
            heading_count=len(current.headings),
        )

    return PageDiff(
        url=current.url,
        status="changed",
        old_title=previous.title,
        new_title=current.title,
        heading_changes=heading_changes,
        heading_count=len(current.headings),
    )


def format_summary(diffs: list[PageDiff], previous_run: str | None = None) -> str:
    """Format a human-readable summary of all page check results."""
    lines: list[str] = []
    if previous_run:
        lines.append(f"Comparing against last run: {previous_run}")
    else:
        lines.append("First run (no previous snapshot found).")
    lines.append("")

    counts = {"changed": 0, "new": 0, "unchanged": 0, "error": 0}

    for item in diffs:
        counts[item.status] += 1
        label = item.status.upper()
        lines.append(f"[{label}] {_sanitize_terminal_text(item.url)}")

        if item.status == "new":
            title_display = _sanitize_terminal_text(item.new_title or "") or "(no title)"
            lines.append(f"  Title: {title_display}")
            lines.append(f"  Headings recorded: {item.heading_count}")
        elif item.status == "unchanged":
            lines.append("  No changes detected.")
        elif item.status == "error":
            lines.append(f"  Error: {_sanitize_terminal_text(item.error or '')}")
        elif item.status == "changed":
            if item.title_changed:
                old_t = _sanitize_terminal_text(item.old_title or "") or "(no title)"
                new_t = _sanitize_terminal_text(item.new_title or "") or "(no title)"
                lines.append("  Title:")
                lines.append(f"    - {old_t}")
                lines.append(f"    + {new_t}")
            if item.heading_changes:
                lines.append("  Headings:")
                for change in item.heading_changes:
                    prefix = "+" if change.kind == "added" else "-"
                    heading_text = _sanitize_terminal_text(change.heading.text)
                    lines.append(
                        f"    {prefix} [{change.heading.level}] {heading_text}"
                    )
        lines.append("")

    lines.append(
        f"Summary: {len(diffs)} checked | "
        f"{counts['changed']} changed | "
        f"{counts['new']} new | "
        f"{counts['unchanged']} unchanged | "
        f"{counts['error']} errors"
    )
    return "\n".join(lines)
