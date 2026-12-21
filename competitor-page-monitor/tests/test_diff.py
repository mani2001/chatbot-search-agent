import unittest

from page_monitor.diff import HeadingChange, PageDiff, diff_page, format_summary
from page_monitor.parser import Heading
from page_monitor.storage import PageSnapshot


class TestDiff(unittest.TestCase):
    def _snap(self, title: str, headings: list[tuple[str, str]]) -> PageSnapshot:
        return PageSnapshot(
            url="https://example.com/product",
            title=title,
            headings=[Heading(level, text) for level, text in headings],
            fetched_at="2026-01-01T00:00:00+00:00",
        )

    def test_new_page(self) -> None:
        current = self._snap("Acme", [("h1", "Hero"), ("h2", "Pricing")])
        result = diff_page(None, current)
        self.assertEqual(result.status, "new")
        self.assertEqual(result.new_title, "Acme")
        self.assertEqual(result.heading_count, 2)

    def test_unchanged_page(self) -> None:
        prev = self._snap("Acme", [("h1", "Hero")])
        curr = self._snap("Acme", [("h1", "Hero")])
        result = diff_page(prev, curr)
        self.assertEqual(result.status, "unchanged")
        self.assertFalse(result.title_changed)
        self.assertEqual(result.heading_changes, [])

    def test_title_and_heading_changes(self) -> None:
        prev = self._snap(
            "Acme v1",
            [("h1", "Hero"), ("h2", "Old Pricing"), ("h2", "FAQ")],
        )
        curr = self._snap(
            "Acme v2",
            [("h1", "Hero"), ("h2", "New Pricing"), ("h2", "FAQ"), ("h3", "Security")],
        )
        result = diff_page(prev, curr)
        self.assertEqual(result.status, "changed")
        self.assertTrue(result.title_changed)
        self.assertEqual(result.old_title, "Acme v1")
        self.assertEqual(result.new_title, "Acme v2")
        self.assertEqual(
            result.heading_changes,
            [
                HeadingChange("removed", Heading("h2", "Old Pricing")),
                HeadingChange("added", Heading("h2", "New Pricing")),
                HeadingChange("added", Heading("h3", "Security")),
            ],
        )

    def test_format_summary_includes_counts_and_changes(self) -> None:
        diffs = [
            PageDiff(
                url="https://a.example",
                status="changed",
                old_title="Old",
                new_title="New",
                heading_changes=[
                    HeadingChange("removed", Heading("h2", "Before")),
                    HeadingChange("added", Heading("h2", "After")),
                ],
            ),
            PageDiff(url="https://b.example", status="unchanged"),
            PageDiff(url="https://c.example", status="error", error="HTTP 500: Server Error"),
        ]
        summary = format_summary(diffs, previous_run="2026-01-01T00:00:00+00:00")
        self.assertIn("Comparing against last run: 2026-01-01T00:00:00+00:00", summary)
        self.assertIn("[CHANGED] https://a.example", summary)
        self.assertIn("- Old", summary)
        self.assertIn("+ New", summary)
        self.assertIn("- [h2] Before", summary)
        self.assertIn("+ [h2] After", summary)
        self.assertIn("[UNCHANGED] https://b.example", summary)
        self.assertIn("[ERROR] https://c.example", summary)
        self.assertIn(
            "Summary: 3 checked | 1 changed | 0 new | 1 unchanged | 1 errors",
            summary,
        )

    def test_format_summary_strips_terminal_control_sequences(self) -> None:
        diffs = [
            PageDiff(
                url="https://a.example",
                status="changed",
                old_title="Old\x1b[2JTitle",
                new_title="New\r\x1b[31mTitle\x1b[0m",
                heading_changes=[
                    HeadingChange("added", Heading("h1", "Clean\x07\x1b]0;pwned\x07Heading")),
                ],
            )
        ]
        summary = format_summary(diffs)
        self.assertNotIn("\x1b", summary)
        self.assertNotIn("\x07", summary)
        self.assertNotIn("\r", summary)
        self.assertIn("- OldTitle", summary)
        self.assertIn("+ NewTitle", summary)
        self.assertIn("+ [h1] CleanHeading", summary)

    def test_format_summary_preserves_unicode_joiners_and_strips_bidi_controls(self) -> None:
        diffs = [
            PageDiff(
                url="https://a.example",
                status="new",
                new_title="Team \U0001f469\u200d\U0001f4bb \u202eSpoof\u202c",
                heading_count=0,
            )
        ]
        summary = format_summary(diffs)
        self.assertIn("Team \U0001f469\u200d\U0001f4bb Spoof", summary)
        self.assertNotIn("\u202e", summary)
        self.assertNotIn("\u202c", summary)


if __name__ == "__main__":
    unittest.main()
