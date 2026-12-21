from http.client import HTTPException
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DEFAULT_TIMEOUT = 15.0
DEFAULT_MAX_BYTES = 5 * 1024 * 1024  # 5 MiB
DEFAULT_USER_AGENT = "competitor-page-monitor/0.1 (+https://github.com/local/competitor-page-monitor)"

_META_CHARSET_RE = re.compile(
    rb"<meta[^>]+charset=[\"']?\s*([A-Za-z0-9._-]+)",
    re.IGNORECASE,
)


def _detect_html_charset(raw: bytes) -> str | None:
    match = _META_CHARSET_RE.search(raw[:4096])
    if match:
        return match.group(1).decode("ascii", errors="ignore") or None
    return None


class FetchError(Exception):
    """Raised when a page cannot be fetched."""


def fetch_html(
    url: str,
    timeout: float = DEFAULT_TIMEOUT,
    user_agent: str = DEFAULT_USER_AGENT,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> str:
    """Fetch a URL and return its decoded HTML body."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise FetchError(f"Invalid URL (must be http or https): {url}")

    try:
        request = Request(
            url,
            headers={
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            },
        )
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise FetchError(
                    f"Response exceeded maximum size of {max_bytes} bytes"
                )
            charset = (
                response.headers.get_content_charset()
                or _detect_html_charset(raw)
                or "utf-8"
            )
            try:
                return raw.decode(charset, errors="replace")
            except LookupError:
                return raw.decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise FetchError(f"HTTP {exc.code}: {exc.reason}") from exc
    except URLError as exc:
        raise FetchError(f"Connection error: {exc.reason}") from exc
    except HTTPException as exc:
        raise FetchError(f"HTTP protocol error: {exc}") from exc
    except ValueError as exc:
        raise FetchError(f"Invalid URL: {exc}") from exc
    except (TimeoutError, OSError) as exc:
        raise FetchError(f"Network error: {exc}") from exc
