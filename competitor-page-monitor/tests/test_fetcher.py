from email.message import Message
from http.client import IncompleteRead
import unittest
from unittest.mock import patch

from page_monitor.fetcher import FetchError, fetch_html


class _FakeResponse:
    def __init__(self, body: bytes, content_type: str = "text/html; charset=utf-8") -> None:
        self._body = body
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def read(self, amt: int = -1) -> bytes:
        if amt < 0:
            return self._body
        return self._body[:amt]

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


class TestFetcher(unittest.TestCase):
    def test_rejects_response_exceeding_max_bytes(self) -> None:
        fake = _FakeResponse(b"a" * 100)
        with patch("page_monitor.fetcher.urlopen", return_value=fake):
            with self.assertRaises(FetchError) as ctx:
                fetch_html("https://example.com", max_bytes=50)
        self.assertIn("maximum size", str(ctx.exception))

    def test_wraps_incomplete_read_as_fetch_error(self) -> None:
        class _TruncatedResponse(_FakeResponse):
            def read(self, amt: int = -1) -> bytes:
                raise IncompleteRead(b"partial", expected=100)

        with patch("page_monitor.fetcher.urlopen", return_value=_TruncatedResponse(b"")):
            with self.assertRaises(FetchError) as ctx:
                fetch_html("https://example.com")
        self.assertIn("HTTP protocol error", str(ctx.exception))

    def test_rejects_malformed_or_non_http_urls(self) -> None:
        for bad_url in ("example.com/no-scheme", "file:///etc/passwd", "https://"):
            with self.assertRaises(FetchError):
                fetch_html(bad_url)

    def test_uses_html_meta_charset_when_header_omits_it(self) -> None:
        body = (
            '<html><head><meta charset="iso-8859-1">'
            "<title>Café Pro</title></head><body><h1>Über</h1></body></html>"
        ).encode("iso-8859-1")
        fake = _FakeResponse(body, content_type="text/html")
        with patch("page_monitor.fetcher.urlopen", return_value=fake):
            html = fetch_html("https://example.com")
        self.assertIn("Café Pro", html)
        self.assertIn("Über", html)


if __name__ == "__main__":
    unittest.main()
