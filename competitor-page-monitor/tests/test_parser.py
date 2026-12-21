import unittest

from page_monitor.parser import Heading, parse_html


class TestParseHTML(unittest.TestCase):
    def test_extracts_title_and_main_headings(self) -> None:
        html = """
        <!doctype html>
        <html>
          <head>
            <title>  Acme   Cloud  &amp;  AI  </title>
          </head>
          <body>
            <h1>Ship <span>Faster</span></h1>
            <h2>Pricing &amp; Plans</h2>
            <h3>Enterprise</h3>
            <h4>Ignored by default</h4>
          </body>
        </html>
        """
        result = parse_html(html)
        self.assertEqual(result.title, "Acme Cloud & AI")
        self.assertEqual(
            result.headings,
            [
                Heading("h1", "Ship Faster"),
                Heading("h2", "Pricing & Plans"),
                Heading("h3", "Enterprise"),
            ],
        )

    def test_ignores_script_style_and_empty_headings(self) -> None:
        html = """
        <html>
          <head>
            <style>h1 { color: red; }</style>
            <script>const x = "<h1>Fake</h1>";</script>
            <title>Product Page</title>
          </head>
          <body>
            <h1>   </h1>
            <h2>Real Heading</h2>
            <noscript><h2>No Script Heading</h2></noscript>
          </body>
        </html>
        """
        result = parse_html(html)
        self.assertEqual(result.title, "Product Page")
        self.assertEqual(result.headings, [Heading("h2", "Real Heading")])

    def test_missing_title_and_headings(self) -> None:
        result = parse_html("<html><body><p>Just a paragraph</p></body></html>")
        self.assertEqual(result.title, "")
        self.assertEqual(result.headings, [])

    def test_custom_heading_tags(self) -> None:
        html = "<h1>One</h1><h2>Two</h2><h4>Four</h4>"
        result = parse_html(html, heading_tags=("h1", "h4"))
        self.assertEqual(
            result.headings,
            [Heading("h1", "One"), Heading("h4", "Four")],
        )


if __name__ == "__main__":
    unittest.main()
