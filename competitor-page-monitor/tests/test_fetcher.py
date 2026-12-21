from email.message import Message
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


if __name__ == "__main__":
    unittest.main()
