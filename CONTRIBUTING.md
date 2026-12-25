# Contributing

Small, verifiable pull requests are welcome — especially annual State Council holiday updates and RFC 5545 compatibility fixes.

## Development Setup

Python 3.11+ is required, with **zero third-party runtime dependencies**.

```sh
# 1. Refresh or extend official Hong Kong Observatory astronomical tables
python scripts/fetch_hko.py --start 2025 --end 2035

# 2. Verify all statutory holiday JSON files word-for-word against live www.gov.cn notices
python scripts/fetch_gov_cn.py --verify

# 3. Rebuild all ICS feeds, events.json, manifest.json, and docs/index.html
python scripts/build.py

# 4. Run strict RFC 5545, astronomical, and deduplication tests
python -m unittest discover -s tests -v
```

## Adding a New Year's State Council Holiday Schedule

Every October–December, the General Office of the State Council publishes next year's public holiday notice (`国办发明电`) on `www.gov.cn`:

1. Create `data/statutory/<YYYY>.json` following the schema of existing years, copying the exact `document_number`, `published_date`, `source_url`, and clause `note` text from `www.gov.cn`.
2. Run `python scripts/fetch_gov_cn.py --verify` to prove every clause matches the live government page verbatim.
3. Run `python scripts/build.py` to regenerate `docs/*.ics`, `docs/events.json`, `docs/manifest.json`, and `docs/index.html`.
4. Add deduplication regression assertions for the new year in `tests/test_calendar.py` and run the full test suite.

## Design & Provenance Rules

- Only primary official government (`www.gov.cn`) and observatory (`www.hko.gov.hk`) sources are accepted — no third-party calendar scrapers or guessed dates.
- Keep all repository code, docs, and UI labels in English; keep event titles and descriptions inside `.ics` feeds in Simplified Chinese.
- Follow `DESIGN.md` for any changes to `docs/styles.css`, `docs/app.js`, or the rendered HTML template.
- Never introduce `X-WR-TIMEZONE` headers into floating `VALUE=DATE` feeds.
