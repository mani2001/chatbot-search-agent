# Competitor Page Monitor

A small, zero-dependency Python CLI that fetches competitor product pages, extracts each page's `<title>` and main headings (`h1`–`h3`), diffs them against the previous run saved in JSON, and prints a summary of changes.

## Requirements

- Python 3.10+
- Standard library only (no third-party packages or external APIs)

## Usage

Run directly as a module from the repository root:

```bash
python3 -m page_monitor https://example.com/product https://example.com/pricing
```

Or install in editable mode to use the `page-monitor` command:

```bash
pip install -e .
page-monitor https://example.com/product
```

### Reading URLs from a file

Create a `urls.txt` file (one URL per line; blank lines and `#` comments are ignored):

```text
# Competitor A
https://competitor-a.example/product
https://competitor-a.example/pricing
```

Then run:

```bash
python3 -m page_monitor --urls-file urls.txt --state snapshots.json
```

### Options

| Flag | Default | Description |
| --- | --- | --- |
| `urls` | — | One or more URLs passed as positional arguments |
| `-f`, `--urls-file` | — | Text file with one URL per line (`#` comments ignored) |
| `-s`, `--state` | `snapshots.json` | JSON file storing the last run's snapshots |
| `--timeout` | `15` | HTTP request timeout in seconds |
| `--dry-run` | `false` | Fetch and print diffs without updating the JSON state file |

### Example Output

```text
Comparing against last run: 2026-12-21T18:50:00+00:00

[CHANGED] https://competitor-a.example/product
  Title:
    - Widget Pro
    + Widget Pro AI
  Headings:
    - [h2] Pricing: $10
    + [h2] Pricing: $15
    + [h3] New FAQ

[UNCHANGED] https://competitor-a.example/pricing
  No changes detected.

Summary: 2 checked | 1 changed | 0 new | 1 unchanged | 0 errors
```

Exit code is `0` when all URLs succeed and `1` if one or more URLs fail to fetch (failed URLs preserve their previous snapshot in the JSON state file).

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
