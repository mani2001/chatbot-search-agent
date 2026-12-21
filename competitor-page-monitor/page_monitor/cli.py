import argparse
from pathlib import Path
import sys
from typing import Callable, Sequence

from page_monitor.diff import PageDiff, diff_page, format_summary
from page_monitor.fetcher import DEFAULT_TIMEOUT, FetchError, fetch_html
from page_monitor.parser import DEFAULT_HEADING_TAGS, parse_html
from page_monitor.storage import (
    MonitorState,
    PageSnapshot,
    load_state,
    save_state,
    utc_now_iso,
)


def load_urls_file(path: Path) -> list[str]:
    """Read URLs from a text file (one per line, ignoring blank lines and # comments)."""
    urls: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        urls.append(stripped)
    return urls


def deduplicate_urls(urls: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            result.append(url)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="page-monitor",
        description=(
            "Monitor competitor product pages for title and heading changes "
            "against the last saved JSON snapshot."
        ),
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="One or more page URLs to monitor.",
    )
    parser.add_argument(
        "-f",
        "--urls-file",
        type=Path,
        help="Path to a text file containing URLs (one per line, # comments ignored).",
    )
    parser.add_argument(
        "-s",
        "--state",
        type=Path,
        default=Path("snapshots.json"),
        help="Path to the JSON snapshot file (default: snapshots.json).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT:g}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch pages and print diffs without updating the JSON state file.",
    )
    return parser


def run_monitor(
    urls: Sequence[str],
    state_path: Path,
    *,
    timeout: float = DEFAULT_TIMEOUT,
    dry_run: bool = False,
    fetcher: Callable[[str, float], str] = fetch_html,
    heading_tags: Sequence[str] = DEFAULT_HEADING_TAGS,
) -> tuple[list[PageDiff], str]:
    """Fetch all URLs, diff against saved state, optionally persist, and return (diffs, report)."""
    state = load_state(state_path)
    previous_run = state.last_run
    updated_pages = dict(state.pages)
    run_timestamp = utc_now_iso()
    diffs: list[PageDiff] = []

    for url in deduplicate_urls(urls):
        previous = state.pages.get(url)
        try:
            html = fetcher(url, timeout)
            parsed = parse_html(html, heading_tags=heading_tags)
            snapshot = PageSnapshot(
                url=url,
                title=parsed.title,
                headings=parsed.headings,
                fetched_at=run_timestamp,
            )
            diffs.append(diff_page(previous, snapshot))
            updated_pages[url] = snapshot
        except FetchError as exc:
            diffs.append(PageDiff(url=url, status="error", error=str(exc)))

    if not dry_run:
        save_state(state_path, MonitorState(last_run=run_timestamp, pages=updated_pages))

    report = format_summary(diffs, previous_run=previous_run)
    return diffs, report


def _print_report(report: str) -> None:
    try:
        print(report)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        safe = report.encode(encoding, errors="replace").decode(encoding, errors="replace")
        print(safe)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    urls: list[str] = list(args.urls)
    if args.urls_file is not None:
        if not args.urls_file.exists():
            parser.error(f"URLs file not found: {args.urls_file}")
        urls.extend(load_urls_file(args.urls_file))

    if not urls:
        parser.error("Provide at least one URL as an argument or via --urls-file.")

    diffs, report = run_monitor(
        urls,
        args.state,
        timeout=args.timeout,
        dry_run=args.dry_run,
    )
    _print_report(report)

    has_errors = any(item.status == "error" for item in diffs)
    return 1 if has_errors else 0
