from pathlib import Path
import tempfile
import unittest

from page_monitor.parser import Heading
from page_monitor.storage import MonitorState, PageSnapshot, load_state, save_state


class TestStorage(unittest.TestCase):
    def test_load_missing_file_returns_empty_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            state = load_state(Path(tmpdir) / "does-not-exist.json")
            self.assertIsNone(state.last_run)
            self.assertEqual(state.pages, {})

    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = Path(tmpdir) / "nested" / "snapshots.json"
            original = MonitorState(
                last_run="2026-01-01T12:00:00+00:00",
                pages={
                    "https://example.com": PageSnapshot(
                        url="https://example.com",
                        title="Example",
                        headings=[Heading("h1", "Welcome"), Heading("h2", "Features")],
                        fetched_at="2026-01-01T12:00:00+00:00",
                    )
                },
            )
            save_state(state_path, original)
            loaded = load_state(state_path)

            self.assertEqual(loaded.last_run, original.last_run)
            self.assertEqual(loaded.pages, original.pages)


if __name__ == "__main__":
    unittest.main()
