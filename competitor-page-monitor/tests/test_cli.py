from http.server import BaseHTTPRequestHandler, HTTPServer
import io
from pathlib import Path
import tempfile
import threading
import unittest
from contextlib import redirect_stdout

from page_monitor.cli import load_urls_file, main
from page_monitor.storage import load_state


class _MutablePagesServer:
    """Tiny local HTTP server with mutable HTML responses for end-to-end tests."""

    def __init__(self, pages: dict[str, tuple[int, str]]) -> None:
        self.pages = pages

        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                status, body = outer.pages.get(self.path, (404, "Not Found"))
                encoded = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def log_message(self, format: str, *args: object) -> None:
                return

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "_MutablePagesServer":
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


class TestCLI(unittest.TestCase):
    def test_load_urls_file_ignores_comments_and_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            urls_file = Path(tmpdir) / "urls.txt"
            urls_file.write_text(
                "# Competitor pages\n\n  https://a.example  \nhttps://b.example\n",
                encoding="utf-8",
            )
            self.assertEqual(
                load_urls_file(urls_file),
                ["https://a.example", "https://b.example"],
            )

    def test_end_to_end_monitor_lifecycle(self) -> None:
        pages = {
            "/product": (
                200,
                "<html><head><title>Widget Pro</title></head>"
                "<body><h1>Widget Pro</h1><h2>Pricing: $10</h2></body></html>",
            ),
            "/about": (
                200,
                "<html><head><title>About Us</title></head>"
                "<body><h1>About Us</h1></body></html>",
            ),
        }

        with _MutablePagesServer(pages) as server, tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "snapshots.json"
            urls_file = Path(tmpdir) / "urls.txt"
            product_url = f"{server.base_url}/product"
            about_url = f"{server.base_url}/about"
            urls_file.write_text(f"{product_url}\n{about_url}\n", encoding="utf-8")

            # Run 1: baseline capture
            out1 = io.StringIO()
            with redirect_stdout(out1):
                code1 = main(["--urls-file", str(urls_file), "--state", str(state_path)])
            self.assertEqual(code1, 0)
            self.assertIn(f"[NEW] {product_url}", out1.getvalue())
            self.assertIn("2 new", out1.getvalue())
            self.assertTrue(state_path.exists())

            # Mutate /product page
            server.pages["/product"] = (
                200,
                "<html><head><title>Widget Pro AI</title></head>"
                "<body><h1>Widget Pro</h1><h2>Pricing: $15</h2><h3>New FAQ</h3></body></html>",
            )

            # Run 2 (dry-run): detects change without modifying saved state
            out2 = io.StringIO()
            with redirect_stdout(out2):
                code2 = main(
                    ["--urls-file", str(urls_file), "--state", str(state_path), "--dry-run"]
                )
            self.assertEqual(code2, 0)
            self.assertIn(f"[CHANGED] {product_url}", out2.getvalue())
            self.assertIn("- Widget Pro", out2.getvalue())
            self.assertIn("+ Widget Pro AI", out2.getvalue())
            self.assertIn("- [h2] Pricing: $10", out2.getvalue())
            self.assertIn("+ [h2] Pricing: $15", out2.getvalue())
            self.assertIn("+ [h3] New FAQ", out2.getvalue())
            self.assertIn(f"[UNCHANGED] {about_url}", out2.getvalue())

            # Run 3 (real run): still sees change (since Run 2 was dry-run) and persists it
            out3 = io.StringIO()
            with redirect_stdout(out3):
                code3 = main(["--urls-file", str(urls_file), "--state", str(state_path)])
            self.assertEqual(code3, 0)
            self.assertIn("1 changed | 0 new | 1 unchanged | 0 errors", out3.getvalue())

            # Run 4: now everything is unchanged
            out4 = io.StringIO()
            with redirect_stdout(out4):
                code4 = main(["--urls-file", str(urls_file), "--state", str(state_path)])
            self.assertEqual(code4, 0)
            self.assertIn("0 changed | 0 new | 2 unchanged | 0 errors", out4.getvalue())

    def test_fetch_error_returns_nonzero_and_preserves_previous_snapshot(self) -> None:
        pages = {
            "/ok": (200, "<html><head><title>Stable</title></head><body><h1>Hi</h1></body></html>"),
        }
        with _MutablePagesServer(pages) as server, tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "snapshots.json"
            ok_url = f"{server.base_url}/ok"
            missing_url = f"{server.base_url}/missing"

            out1 = io.StringIO()
            with redirect_stdout(out1):
                code1 = main([ok_url, missing_url, "--state", str(state_path)])
            self.assertEqual(code1, 1)
            self.assertIn(f"[NEW] {ok_url}", out1.getvalue())
            self.assertIn(f"[ERROR] {missing_url}", out1.getvalue())
            self.assertIn("HTTP 404", out1.getvalue())

            # Now break /ok and confirm its previous snapshot is preserved
            server.pages["/ok"] = (500, "Internal Server Error")
            out2 = io.StringIO()
            with redirect_stdout(out2):
                code2 = main([ok_url, "--state", str(state_path)])
            self.assertEqual(code2, 1)
            self.assertIn("HTTP 500", out2.getvalue())

            saved = load_state(state_path)
            self.assertIn(ok_url, saved.pages)
            self.assertEqual(saved.pages[ok_url].title, "Stable")

    def test_non_utf8_stdout_does_not_crash_on_unicode_page(self) -> None:
        pages = {
            "/unicode": (
                200,
                "<html><head><title>Acme™ — Pro €99</title></head>"
                "<body><h1>Fast 🚀</h1></body></html>",
            ),
        }
        with _MutablePagesServer(pages) as server, tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "snapshots.json"
            url = f"{server.base_url}/unicode"
            buf = io.BytesIO()
            ascii_stdout = io.TextIOWrapper(buf, encoding="ascii")
            with redirect_stdout(ascii_stdout):
                code = main([url, "--state", str(state_path)])
            ascii_stdout.flush()
            self.assertEqual(code, 0)
            output = buf.getvalue().decode("ascii")
            self.assertIn("[NEW]", output)
            self.assertIn("Acme?", output)


if __name__ == "__main__":
    unittest.main()
