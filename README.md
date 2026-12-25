<div align="center">

# cn-calendar

**Official-source, zero-duplication Chinese calendar ICS feeds. Statutory holidays, makeup workdays, lunar festivals, and 24 solar terms compiled directly from `gov.cn` and the Hong Kong Observatory.**

[![Website](https://img.shields.io/badge/Website-shanezchang.github.io%2Fcn--calendar-B83227?style=flat-square)](https://shanezchang.github.io/cn-calendar/)
[![CI](https://img.shields.io/github/actions/workflow/status/shanezchang/cn-calendar/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/shanezchang/cn-calendar/actions/workflows/ci.yml)
[![Pages](https://img.shields.io/github/actions/workflow/status/shanezchang/cn-calendar/pages.yml?branch=main&style=flat-square&label=Pages)](https://github.com/shanezchang/cn-calendar/actions/workflows/pages.yml)
[![Statutory](https://img.shields.io/badge/Statutory-2025--2027-0B6E58?style=flat-square)](data/statutory)
[![Astronomical](https://img.shields.io/badge/Lunar%20%26%20Solar-2025--2035-205EA6?style=flat-square)](data/hko)
[![License](https://img.shields.io/badge/License-MIT-5A5E65?style=flat-square)](LICENSE)

<p>
  <a href="https://shanezchang.github.io/cn-calendar/"><strong>Interactive Explorer</strong></a> &nbsp;|&nbsp;
  <a href="#subscription-feeds">Feeds</a> &nbsp;|&nbsp;
  <a href="#official-sources">Official Sources</a> &nbsp;|&nbsp;
  <a href="#deduplication-rules">Deduplication</a> &nbsp;|&nbsp;
  <a href="#local-verification">Build &amp; Verify</a> &nbsp;|&nbsp;
  <a href="DESIGN.md">Design Spec</a> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/preview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/preview-light.png" />
  <img src="docs/assets/preview-light.png" alt="cn-calendar interactive year explorer and ICS feed reference" width="100%" />
</picture>

<sub>Interactive year ledger and feed reference at <a href="https://shanezchang.github.io/cn-calendar/">shanezchang.github.io/cn-calendar</a> — adapts to Light and Dark appearance.</sub>

</div>

<br />

Most public Chinese holiday `.ics` feeds either rely on unverified third-party mirrors, split a 9-day holiday into 9 repetitive daily banners, duplicate `端午`/`中秋`/`冬至` across holiday and lunar layers, or ship RFC 5545 `DTSTART == DTEND` zero-day bugs on makeup workdays.

**cn-calendar** compiles static, strictly validated `.ics` feeds directly from two primary official sources. The repository, code, and documentation stay in English; calendar summaries and descriptions inside the `.ics` feeds are concise Simplified Chinese for daily reading in Google Calendar, Apple Calendar, and Outlook.

## Subscription Feeds

Subscribe to **`all.ics`** for one clean zero-duplication calendar, or combine **`rest.ics` + `work.ics` + `almanac.ics`** for three-color separation (exact disjoint partition of `all.ics`, zero overlap):

| Feed | Calendar Name | Coverage | Events | ICS URL |
|---|---|---|---:|---|
| **Unified (Recommended)** | `中国日历（节假日·农历·节气）` | Statutory + Lunar + 24 Solar Terms (deduplicated) | 393 | `https://shanezchang.github.io/cn-calendar/all.ics` |
| **Statutory & Workdays** | `中国法定节假日与调休` | State Council rest spans (`休`) + workdays (`班`) | 36 | `https://shanezchang.github.io/cn-calendar/holidays.ics` |
| **Statutory Holidays Only** | `中国法定节假日（休）` | Rest spans only (green color-coding) | 20 | `https://shanezchang.github.io/cn-calendar/rest.ics` |
| **Makeup Workdays Only** | `中国调休补班（班）` | Makeup workdays only (alert color-coding) | 16 | `https://shanezchang.github.io/cn-calendar/work.ics` |
| **Lunar & Solar (Deduplicated)** | `中国传统农历与节气` | Deduplicated companion to `rest.ics` + `work.ics` | 357 | `https://shanezchang.github.io/cn-calendar/almanac.ics` |
| **Traditional Lunar Festivals** | `中国传统农历节日` | 9 canonical festivals, leap months excluded | 99 | `https://shanezchang.github.io/cn-calendar/festivals.ics` |
| **24 Solar Terms** | `中国二十四节气` | All 24 solar terms (`2025–2035`) | 264 | `https://shanezchang.github.io/cn-calendar/solar-terms.ics` |

- **Google Calendar**: Settings -> Add calendar -> **From URL** -> paste the `.ics` URL (or use the one-click Google button on the [landing page](https://shanezchang.github.io/cn-calendar/)).
- **Apple Calendar (iOS / macOS)**: New Calendar Subscription -> paste `webcal://shanezchang.github.io/cn-calendar/all.ics`.

## Official Sources

1. **Statutory Public Holidays & Makeup Workdays (`2025–2027`)** — General Office of the State Council (`www.gov.cn`):
   - **2025**: `国办发明电〔2024〕12号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202411/content_6986383.htm), published `2024-11-12`)
   - **2026**: `国办发明电〔2025〕7号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202511/content_7047091.htm), published `2025-11-04`)
   - **2027**: `国办发明电〔2026〕10号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202611/content_7085102.htm), published `2026-11-05`)
   - Every `VEVENT` embeds the exact State Council document number in `DESCRIPTION` and links directly to `www.gov.cn` via `URL`.
2. **Traditional Lunar Festivals & 24 Solar Terms (`2025–2035`)** — [Hong Kong Observatory](https://www.hko.gov.hk/en/gts/time/calendar/index_files/tindex_e.htm) official Gregorian-Lunar conversion tables (UTC+8, aligned with GB/T 33661-2017):
   - Leap lunar months (`閏*`, e.g., `2025 閏六月`) are explicitly excluded from traditional festivals.
   - Chinese New Year's Eve (`除夕`) is computed directly as the day before `正月初一`, handling both 29-day and 30-day 12th lunar months accurately.

## Deduplication Rules

Inside `all.ics`, layers merge deterministically:

- **Continuous statutory bars**: Multi-day holidays render as a single bar (`春节（休）`, `国庆节（休）`, etc.) instead of repeating one event per day.
- **Single-day anchors inside long breaks**: `除夕`, `春节（初一）`, and `清明（节气）` remain pinned on their exact dates inside the Spring Festival and Qingming spans.
- **Zero overlap on single-day/holiday collisions**: `端午节` and `中秋节` are omitted whenever a statutory holiday covers that date (and appear automatically for future years before State Council notices are released). `冬至` lives strictly in 24 Solar Terms.
- **RFC 5545 & timezone hygiene**: Strict CRLF endings, ≤ 75-octet UTF-8 safe line folding, exclusive `DTEND > DTSTART`, `TRANSP:TRANSPARENT` (never blocks Free/Busy), and pure floating `VALUE=DATE` with no `X-WR-TIMEZONE` header so dates render identically across `America/New_York`, `Asia/Shanghai`, and `UTC` accounts.

## Local Verification

Python 3.11+ with **zero third-party runtime dependencies**:

```sh
# Fetch or refresh official Hong Kong Observatory tables (2025–2035)
python scripts/fetch_hko.py --start 2025 --end 2035

# Verify every clause in data/statutory/*.json verbatim against live www.gov.cn pages
python scripts/fetch_gov_cn.py --verify

# Check whether www.gov.cn has published next year's State Council holiday notice
python scripts/fetch_gov_cn.py --probe-year 2028

# Build all 7 ICS feeds, events.json, manifest.json, and docs/index.html
python scripts/build.py

# Run strict RFC 5545, astronomical, and zero-duplication tests
python -m unittest discover -s tests -v
```

A scheduled GitHub Actions workflow ([check-gov-cn.yml](.github/workflows/check-gov-cn.yml)) probes `www.gov.cn` weekly from October through December and opens an issue automatically as soon as the next year's State Council notice is published.

## Repository Layout

- `data/statutory/` — Verified annual State Council holiday JSON definitions with `gov.cn` provenance.
- `data/hko/` — Cached official Hong Kong Observatory Gregorian-Lunar text tables (`2025–2035`).
- `scripts/` — Zero-dependency fetchers, `gov.cn` verbatim verifier, and deterministic ICS/site builder.
- `docs/` — Generated GitHub Pages site (`index.html`, `styles.css`, `app.js`, self-hosted Geist fonts, `*.ics`, `events.json`, `manifest.json`).
- `tests/` — RFC 5545 octet-folding, CRLF, timezone-hygiene, astronomical, and deduplication tests.

See [CONTRIBUTING.md](CONTRIBUTING.md) for adding a new year's notice and [SECURITY.md](SECURITY.md) for security reporting. Released under the [MIT License](LICENSE).
