# cn-calendar

Official-source, zero-duplication Chinese calendar ICS subscription feeds hosted on GitHub Pages.

Repository, code, documentation, and automation are maintained in English; calendar event summaries and descriptions inside the `.ics` feeds are written in Simplified Chinese for daily readability in Google Calendar, Apple Calendar, and Outlook.

## Subscription Feeds

Browse the landing page at **<https://shanezchang.github.io/cn-calendar/>** or subscribe directly by URL:

| Feed | Chinese Calendar Name | Scope | ICS URL |
|---|---|---|---|
| **Unified (Recommended)** | `中国日历（节假日·农历·节气）` | Statutory holidays & makeup workdays + traditional lunar festivals + 24 solar terms (zero duplication) | `https://shanezchang.github.io/cn-calendar/all.ics` |
| **Statutory Holidays & Workdays** | `中国法定节假日与调休` | Official State Council rest spans (`休`) and makeup workdays (`班`) | `https://shanezchang.github.io/cn-calendar/holidays.ics` |
| **Statutory Holidays Only** | `中国法定节假日（休）` | Rest spans only (ideal for green color-coding) | `https://shanezchang.github.io/cn-calendar/rest.ics` |
| **Makeup Workdays Only** | `中国调休补班（班）` | Makeup workdays only (ideal for red color-coding) | `https://shanezchang.github.io/cn-calendar/work.ics` |
| **Traditional Lunar Festivals** | `中国传统农历节日` | 9 canonical lunar festivals (`2025–2030`) | `https://shanezchang.github.io/cn-calendar/festivals.ics` |
| **24 Solar Terms** | `中国二十四节气` | All 24 solar terms (`2025–2030`) | `https://shanezchang.github.io/cn-calendar/solar-terms.ics` |

## Primary Official Sources

No third-party calendar aggregators or hand-approximated lunar formulas are used:

1. **Statutory Public Holidays & Makeup Workdays (`2025–2027`)**:
   - Official notices issued by the **General Office of the State Council of the PRC (`www.gov.cn`)**:
     - **2025**: `国办发明电〔2024〕12号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202411/content_6986383.htm))
     - **2026**: `国办发明电〔2025〕7号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202511/content_7047091.htm))
     - **2027**: `国办发明电〔2026〕10号` ([gov.cn](https://www.gov.cn/zhengce/zhengceku/202611/content_7085102.htm))
   - Every statutory event cites the exact document number and official `gov.cn` URL in its `DESCRIPTION`.
2. **Traditional Lunar Festivals & 24 Solar Terms (`2025–2030`)**:
   - Official **Hong Kong Observatory** Gregorian-Lunar Calendar Conversion Tables (`www.hko.gov.hk`, UTC+8 / aligned with GB/T 33661-2017).
   - Leap lunar months (`閏*`) are explicitly excluded from traditional festivals; Chinese New Year's Eve (`除夕`) is computed directly as the day prior to `正月初一` (accurately handling both 29-day and 30-day 12th lunar months).

## Deduplication Rules (`all.ics`)

To keep the unified feed clean without losing key cultural anchors:

- **Multi-day spanning bars**: Statutory holidays render as a single continuous bar (e.g., `春节（休）` spanning 9 days) instead of spamming separate daily events.
- **Strictly deduplicated**: `端午节` and `中秋节` are omitted when already covered by a statutory holiday on that date; `冬至` appears exclusively once under 24 Solar Terms.
- **Long-holiday single-day anchors**: Inside multi-day `春节（休）` and `清明节（休）` bars, exact single-day markers are preserved for `除夕`, `春节（初一）`, and `清明（节气）`.
- **Non-statutory lunar festivals**: `腊八节`, `元宵节`, `龙抬头`, `七夕节`, and `重阳节` are always included.

## RFC 5545 & Timezone Hygiene

- Strict **CRLF** (`\r\n`) line endings and **≤ 75-octet** UTF-8 safe line folding.
- Strictly exclusive `DTEND;VALUE=DATE` (`DTEND > DTSTART` asserted on every event — zero 0-day makeup-workday bugs).
- Pure floating `VALUE=DATE` all-day events with `TRANSP:TRANSPARENT` (never blocks Free/Busy and carries no forced `X-WR-TIMEZONE` header, rendering accurately regardless of whether your calendar account is set to `America/New_York`, `Asia/Shanghai`, or `UTC`).

## Local Development & Verification

Requires Python 3.11+ with **zero third-party dependencies**:

```bash
# Refresh cached official HKO astronomical tables (2025–2030)
python scripts/fetch_hko.py --start 2025 --end 2030

# Verify all data/statutory/*.json clauses against live www.gov.cn pages
python scripts/fetch_gov_cn.py --verify

# Build all 6 ICS feeds, manifest.json, and docs/index.html
python scripts/build.py

# Run strict RFC 5545, astronomical, and zero-duplication tests
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
