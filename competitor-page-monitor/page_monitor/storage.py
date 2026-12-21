from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile

from page_monitor.parser import Heading


@dataclass
class PageSnapshot:
    url: str
    title: str
    headings: list[Heading]
    fetched_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "url": self.url,
            "title": self.title,
            "headings": [h.to_dict() for h in self.headings],
            "fetched_at": self.fetched_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "PageSnapshot":
        raw_headings = data.get("headings", [])
        headings = [
            Heading.from_dict(item)
            for item in raw_headings
            if isinstance(item, dict) and "level" in item and "text" in item
        ]
        return cls(
            url=str(data["url"]),
            title=str(data.get("title", "")),
            headings=headings,
            fetched_at=str(data.get("fetched_at", "")),
        )


@dataclass
class MonitorState:
    last_run: str | None
    pages: dict[str, PageSnapshot]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_state(path: Path) -> MonitorState:
    """Load saved monitor state from JSON, or return an empty state if missing."""
    if not path.exists():
        return MonitorState(last_run=None, pages={})

    data = json.loads(path.read_text(encoding="utf-8"))
    pages: dict[str, PageSnapshot] = {}
    for url, raw_page in data.get("pages", {}).items():
        if isinstance(raw_page, dict):
            page_dict = dict(raw_page)
            page_dict.setdefault("url", url)
            pages[url] = PageSnapshot.from_dict(page_dict)
    return MonitorState(last_run=data.get("last_run"), pages=pages)


def save_state(path: Path, state: MonitorState) -> None:
    """Atomically write monitor state to JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_run": state.last_run,
        "pages": {url: snap.to_dict() for url, snap in state.pages.items()},
    }
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".tmp_state_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(serialized)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
