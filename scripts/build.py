"""Deterministic RFC 5545 ICS builder for cn-calendar.

Official primary sources:
1. State Council of the PRC (www.gov.cn) annual public holiday notices -> data/statutory/*.json
2. Hong Kong Observatory (www.hko.gov.hk) Gregorian-Lunar conversion tables -> data/hko/T*c.txt
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATUTORY_DIR = ROOT / "data" / "statutory"
HKO_DIR = ROOT / "data" / "hko"
DOCS_DIR = ROOT / "docs"
PAGES_BASE_URL = "https://shanezchang.github.io/cn-calendar"
PROD_ID = "-//Shane Chang//cn-calendar//EN"

TRAD_TO_SIMP_TERM: dict[str, str] = {
    "小寒": "小寒",
    "大寒": "大寒",
    "立春": "立春",
    "雨水": "雨水",
    "驚蟄": "惊蛰",
    "惊蛰": "惊蛰",
    "春分": "春分",
    "清明": "清明",
    "穀雨": "谷雨",
    "谷雨": "谷雨",
    "立夏": "立夏",
    "小滿": "小满",
    "小满": "小满",
    "芒種": "芒种",
    "芒种": "芒种",
    "夏至": "夏至",
    "小暑": "小暑",
    "大暑": "大暑",
    "立秋": "立秋",
    "處暑": "处暑",
    "处暑": "处暑",
    "白露": "白露",
    "秋分": "秋分",
    "寒露": "寒露",
    "霜降": "霜降",
    "立冬": "立冬",
    "小雪": "小雪",
    "大雪": "大雪",
    "冬至": "冬至",
}

TERM_SLUGS: dict[str, str] = {
    "小寒": "xiaohan",
    "大寒": "dahan",
    "立春": "lichun",
    "雨水": "yushui",
    "惊蛰": "jingzhe",
    "春分": "chunfen",
    "清明": "qingming",
    "谷雨": "guyu",
    "立夏": "lixia",
    "小满": "xiaoman",
    "芒种": "mangzhong",
    "夏至": "xiazhi",
    "小暑": "xiaoshu",
    "大暑": "dashu",
    "立秋": "liqiu",
    "处暑": "chushu",
    "白露": "bailu",
    "秋分": "qiufen",
    "寒露": "hanlu",
    "霜降": "shuangjiang",
    "立冬": "lidong",
    "小雪": "xiaoxue",
    "大雪": "daxue",
    "冬至": "dongzhi",
}

LUNAR_MONTH_MAP: dict[str, int] = {
    "正月": 1,
    "二月": 2,
    "三月": 3,
    "四月": 4,
    "五月": 5,
    "六月": 6,
    "七月": 7,
    "八月": 8,
    "九月": 9,
    "十月": 10,
    "十一月": 11,
    "十二月": 12,
}

LUNAR_DAY_MAP: dict[str, int] = {
    "初一": 1,
    "初二": 2,
    "初三": 3,
    "初四": 4,
    "初五": 5,
    "初六": 6,
    "初七": 7,
    "初八": 8,
    "初九": 9,
    "初十": 10,
    "十一": 11,
    "十二": 12,
    "十三": 13,
    "十四": 14,
    "十五": 15,
    "十六": 16,
    "十七": 17,
    "十八": 18,
    "十九": 19,
    "二十": 20,
    "廿一": 21,
    "廿二": 22,
    "廿三": 23,
    "廿四": 24,
    "廿五": 25,
    "廿六": 26,
    "廿七": 27,
    "廿八": 28,
    "廿九": 29,
    "三十": 30,
}

# Canonical non-solar-term traditional lunar festivals (冬至 belongs strictly to 24 Solar Terms).
# Format: (month, day) -> (slug, display_name, lunar_label)
FIXED_LUNAR_FESTIVALS: dict[tuple[int, int], tuple[str, str, str]] = {
    (1, 1): ("spring-day1", "春节（初一）", "农历正月初一"),
    (1, 15): ("lantern", "元宵节", "农历正月十五"),
    (2, 2): ("longtaitou", "龙抬头", "农历二月初二"),
    (5, 5): ("dragon-boat", "端午节", "农历五月初五"),
    (7, 7): ("qixi", "七夕节", "农历七月初七"),
    (8, 15): ("mid-autumn", "中秋节", "农历八月十五"),
    (9, 9): ("double-ninth", "重阳节", "农历九月初九"),
    (12, 8): ("laba", "腊八节", "农历腊月初八"),
}


@dataclass(frozen=True)
class HkoDay:
    gregorian: dt.date
    lunar_month: int
    lunar_day: int
    is_leap: bool
    lunar_raw: str
    solar_term: str | None


@dataclass(frozen=True)
class CalendarEvent:
    uid: str
    summary: str
    start: dt.date
    end_exclusive: dt.date
    description: str
    categories: str
    dtstamp: str


def _parse_hko_line(line: str) -> tuple[dt.date, str, str | None] | None:
    m = re.match(
        r"^\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s+(\S+)\s+星期[一二三四五六日]\s*(\S*)\s*$",
        line,
    )
    if not m:
        return None
    y, mo, da, lunar_tok, term_tok = m.groups()
    gdate = dt.date(int(y), int(mo), int(da))
    term: str | None = None
    if term_tok:
        if term_tok not in TRAD_TO_SIMP_TERM:
            raise ValueError(f"Unrecognized HKO solar term '{term_tok}' on {gdate}")
        term = TRAD_TO_SIMP_TERM[term_tok]
    return gdate, lunar_tok, term


def load_hko_days() -> list[HkoDay]:
    files = sorted(HKO_DIR.glob("T*c.txt"))
    if not files:
        raise FileNotFoundError(f"No HKO calendar tables found in {HKO_DIR}. Run scripts/fetch_hko.py first.")

    raw_rows: list[tuple[dt.date, str, str | None]] = []
    for path in files:
        for line in path.read_text(encoding="utf-8").splitlines():
            parsed = _parse_hko_line(line)
            if parsed:
                raw_rows.append(parsed)

    raw_rows.sort(key=lambda r: r[0])

    # Determine the lunar month for the very first row by looking ahead to the first month header.
    first_month: int | None = None
    for _, ltok, _ in raw_rows:
        clean = ltok.lstrip("閏闰")
        if clean in LUNAR_MONTH_MAP:
            mnum = LUNAR_MONTH_MAP[clean]
            first_month = 12 if mnum == 1 else mnum - 1
            break
    if first_month is None:
        raise RuntimeError("Failed to determine initial lunar month from HKO tables.")

    cur_month = first_month
    cur_leap = False
    days: list[HkoDay] = []

    for gdate, ltok, term in raw_rows:
        if ltok.startswith(("閏", "闰")):
            base = ltok[1:]
            if base not in LUNAR_MONTH_MAP:
                raise ValueError(f"Unrecognized leap lunar month '{ltok}' on {gdate}")
            cur_month = LUNAR_MONTH_MAP[base]
            cur_leap = True
            lday = 1
        elif ltok in LUNAR_MONTH_MAP:
            cur_month = LUNAR_MONTH_MAP[ltok]
            cur_leap = False
            lday = 1
        elif ltok in LUNAR_DAY_MAP:
            lday = LUNAR_DAY_MAP[ltok]
        else:
            raise ValueError(f"Unrecognized lunar token '{ltok}' on {gdate}")

        days.append(
            HkoDay(
                gregorian=gdate,
                lunar_month=cur_month,
                lunar_day=lday,
                is_leap=cur_leap,
                lunar_raw=ltok,
                solar_term=term,
            )
        )

    return days


def load_statutory_years() -> list[dict[str, Any]]:
    files = sorted(STATUTORY_DIR.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"No statutory holiday JSON files found in {STATUTORY_DIR}.")
    return [json.loads(p.read_text(encoding="utf-8")) for p in files]


def _escape_ics_text(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _fold_ics_line(line: str, max_octets: int = 75) -> str:
    """RFC 5545 Section 3.1 line folding at UTF-8 octet boundaries."""
    raw = line.encode("utf-8")
    if len(raw) <= max_octets:
        return line

    chunks: list[str] = []
    current = ""
    limit = max_octets
    for ch in line:
        ch_bytes = len(ch.encode("utf-8"))
        if len(current.encode("utf-8")) + ch_bytes > limit:
            chunks.append(current)
            current = " " + ch
            limit = max_octets
        else:
            current += ch
    if current:
        chunks.append(current)
    return "\r\n".join(chunks)


def render_ics(cal_name: str, cal_desc: str, events: list[CalendarEvent]) -> str:
    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PROD_ID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape_ics_text(cal_name)}",
        f"X-WR-CALDESC:{_escape_ics_text(cal_desc)}",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D",
        "X-PUBLISHED-TTL:P1D",
    ]

    sorted_events = sorted(events, key=lambda e: (e.start, e.end_exclusive, e.uid))
    seen_uids: set[str] = set()

    for ev in sorted_events:
        if ev.uid in seen_uids:
            raise ValueError(f"Duplicate UID detected: {ev.uid}")
        if ev.end_exclusive <= ev.start:
            raise ValueError(
                f"Invalid RFC 5545 all-day span for '{ev.summary}': {ev.start}..{ev.end_exclusive}"
            )
        seen_uids.add(ev.uid)
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{ev.uid}",
                f"DTSTAMP:{ev.dtstamp}",
                f"DTSTART;VALUE=DATE:{ev.start.strftime('%Y%m%d')}",
                f"DTEND;VALUE=DATE:{ev.end_exclusive.strftime('%Y%m%d')}",
                f"SUMMARY:{_escape_ics_text(ev.summary)}",
                f"DESCRIPTION:{_escape_ics_text(ev.description)}",
                f"CATEGORIES:{_escape_ics_text(ev.categories)}",
                "STATUS:CONFIRMED",
                "TRANSP:TRANSPARENT",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    folded = [_fold_ics_line(ln) for ln in lines]
    return "\r\n".join(folded) + "\r\n"


def _lunar_label(day: HkoDay) -> str:
    mnames = ["", "正月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "冬月", "腊月"]
    dnames = [
        "", "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
        "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
        "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
    ]
    prefix = "闰" if day.is_leap else ""
    return f"农历{prefix}{mnames[day.lunar_month]}{dnames[day.lunar_day]}"


def build_all() -> dict[str, Any]:
    statutory_years = load_statutory_years()
    hko_days = load_hko_days()

    rest_events: list[CalendarEvent] = []
    work_events: list[CalendarEvent] = []
    statutory_rest_dates: dict[dt.date, str] = {}

    for ydata in statutory_years:
        year = int(ydata["year"])
        doc_no = ydata["document_number"]
        src_url = ydata["source_url"]
        pub_date = dt.date.fromisoformat(ydata["published_date"])
        stamp = pub_date.strftime("%Y%m%dT000000Z")

        for h in ydata["holidays"]:
            start = dt.date.fromisoformat(h["start"])
            end_inc = dt.date.fromisoformat(h["end"])
            end_exc = end_inc + dt.timedelta(days=1)
            span_days = (end_inc - start).days + 1
            desc = f"{h['note']}\n依据：国务院办公厅 {doc_no}\n原文：{src_url}"

            rest_events.append(
                CalendarEvent(
                    uid=f"cn-cal-rest-{year}-{h['slug']}@shanezchang.github.io",
                    summary=f"{h['name']}（休）",
                    start=start,
                    end_exclusive=end_exc,
                    description=desc,
                    categories="法定节假日",
                    dtstamp=stamp,
                )
            )
            cur = start
            while cur <= end_inc:
                statutory_rest_dates[cur] = h["name"]
                cur += dt.timedelta(days=1)

            for w_raw in h.get("workdays", []):
                w_date = dt.date.fromisoformat(w_raw)
                w_desc = f"{h['name']}调休补班。\n{h['note']}\n依据：国务院办公厅 {doc_no}\n原文：{src_url}"
                work_events.append(
                    CalendarEvent(
                        uid=f"cn-cal-work-{year}-{h['slug']}-{w_date.strftime('%Y%m%d')}@shanezchang.github.io",
                        summary=f"{h['name']}（班）",
                        start=w_date,
                        end_exclusive=w_date + dt.timedelta(days=1),
                        description=w_desc,
                        categories="调休补班",
                        dtstamp=stamp,
                    )
                )

    holidays_events = rest_events + work_events

    # Build standalone Traditional Lunar Festivals & 24 Solar Terms from official HKO tables.
    festival_events: list[CalendarEvent] = []
    solar_term_events: list[CalendarEvent] = []

    hko_stamp = "20260101T000000Z"
    day_by_date = {d.gregorian: d for d in hko_days}

    for d in hko_days:
        y = d.gregorian.year
        hko_url = f"https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T{y}c.txt"

        if not d.is_leap and (d.lunar_month, d.lunar_day) in FIXED_LUNAR_FESTIVALS:
            slug, name, llabel = FIXED_LUNAR_FESTIVALS[(d.lunar_month, d.lunar_day)]
            # Automatically emit 除夕 on the exact day before 正月初一 (handles 29-day and 30-day 腊月).
            if (d.lunar_month, d.lunar_day) == (1, 1):
                eve = d.gregorian - dt.timedelta(days=1)
                eve_info = day_by_date.get(eve)
                eve_lunar = _lunar_label(eve_info) if eve_info else "农历除夕"
                festival_events.append(
                    CalendarEvent(
                        uid=f"cn-cal-festival-{eve.year}-chuxi-{eve.strftime('%Y%m%d')}@shanezchang.github.io",
                        summary="除夕",
                        start=eve,
                        end_exclusive=eve + dt.timedelta(days=1),
                        description=f"传统农历节日（{eve_lunar}，春节前夜）。\n数据来源：香港天文台官方公历农历对照表（东八区 / GB/T 33661）\n原文：{hko_url}",
                        categories="传统节日",
                        dtstamp=hko_stamp,
                    )
                )
            festival_events.append(
                CalendarEvent(
                    uid=f"cn-cal-festival-{y}-{slug}-{d.gregorian.strftime('%Y%m%d')}@shanezchang.github.io",
                    summary=name,
                    start=d.gregorian,
                    end_exclusive=d.gregorian + dt.timedelta(days=1),
                    description=f"传统农历节日（{llabel}）。\n数据来源：香港天文台官方公历农历对照表（东八区 / GB/T 33661）\n原文：{hko_url}",
                    categories="传统节日",
                    dtstamp=hko_stamp,
                )
            )

        if d.solar_term:
            term = d.solar_term
            slug = TERM_SLUGS[term]
            solar_term_events.append(
                CalendarEvent(
                    uid=f"cn-cal-term-{y}-{slug}-{d.gregorian.strftime('%Y%m%d')}@shanezchang.github.io",
                    summary=term,
                    start=d.gregorian,
                    end_exclusive=d.gregorian + dt.timedelta(days=1),
                    description=f"二十四节气 · {term}（{_lunar_label(d)}）。\n数据来源：香港天文台官方公历农历对照表（东八区 / GB/T 33661）\n原文：{hko_url}",
                    categories="二十四节气",
                    dtstamp=hko_stamp,
                )
            )

    # Build unified zero-duplication feed (`all.ics`):
    # - Keep all statutory holiday bars & makeup workdays.
    # - Inside long statutory holidays, keep single-day anchors: 除夕, 春节（初一）, 清明（节气）.
    # - Strictly deduplicate 端午节 & 中秋节 whenever covered by a statutory holiday on that date.
    # - 冬至 appears exclusively once under 24 Solar Terms (never duplicated as a festival).
    unified_events: list[CalendarEvent] = list(holidays_events)
    for fev in festival_events:
        covered_by = statutory_rest_dates.get(fev.start)
        if fev.summary in ("端午节", "中秋节") and covered_by is not None:
            continue
        unified_events.append(fev)

    for sev in solar_term_events:
        if sev.summary == "清明" and sev.start in statutory_rest_dates:
            unified_events.append(
                CalendarEvent(
                    uid=sev.uid,
                    summary="清明（节气）",
                    start=sev.start,
                    end_exclusive=sev.end_exclusive,
                    description=sev.description,
                    categories=sev.categories,
                    dtstamp=sev.dtstamp,
                )
            )
        else:
            unified_events.append(sev)

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    feeds_spec = [
        (
            "all.ics",
            "Unified (Zero-Duplication)",
            "中国日历（节假日·农历·节气）",
            "China official statutory holidays & makeup workdays (gov.cn), traditional lunar festivals, and 24 solar terms (HKO), deduplicated.",
            unified_events,
        ),
        (
            "holidays.ics",
            "Statutory Holidays & Workdays",
            "中国法定节假日与调休",
            "China statutory public holidays and makeup workdays from State Council official notices (www.gov.cn).",
            holidays_events,
        ),
        (
            "rest.ics",
            "Statutory Holidays Only",
            "中国法定节假日（休）",
            "China statutory public holidays only (for color-coded rest calendar).",
            rest_events,
        ),
        (
            "work.ics",
            "Makeup Workdays Only",
            "中国调休补班（班）",
            "China statutory makeup workdays only (for color-coded workday alert calendar).",
            work_events,
        ),
        (
            "festivals.ics",
            "Traditional Lunar Festivals",
            "中国传统农历节日",
            "Canonical Chinese traditional lunar festivals derived from Hong Kong Observatory tables (UTC+8).",
            festival_events,
        ),
        (
            "solar-terms.ics",
            "24 Solar Terms",
            "中国二十四节气",
            "All 24 Chinese solar terms derived from Hong Kong Observatory official astronomical tables (UTC+8).",
            solar_term_events,
        ),
    ]

    manifest_feeds: list[dict[str, Any]] = []
    for filename, en_label, cal_name, cal_desc, evs in feeds_spec:
        ics_content = render_ics(cal_name, cal_desc, evs)
        out_path = DOCS_DIR / filename
        out_path.write_bytes(ics_content.encode("utf-8"))
        manifest_feeds.append(
            {
                "file": filename,
                "url": f"{PAGES_BASE_URL}/{filename}",
                "label": en_label,
                "cal_name": cal_name,
                "description": cal_desc,
                "event_count": len(evs),
            }
        )

    statutory_meta = [
        {
            "year": int(y["year"]),
            "document_number": y["document_number"],
            "published_date": y["published_date"],
            "source_url": y["source_url"],
        }
        for y in statutory_years
    ]
    hko_years = sorted({d.gregorian.year for d in hko_days})

    manifest = {
        "project": "cn-calendar",
        "repository": "https://github.com/shanezchang/cn-calendar",
        "pages_base_url": PAGES_BASE_URL,
        "statutory_years": [m["year"] for m in statutory_meta],
        "astronomical_years": hko_years,
        "sources": {
            "statutory": statutory_meta,
            "astronomical": "Hong Kong Observatory Gregorian-Lunar Calendar Conversion Tables (https://www.hko.gov.hk)",
        },
        "feeds": manifest_feeds,
    }
    (DOCS_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (DOCS_DIR / "index.html").write_text(render_landing_html(manifest), encoding="utf-8")
    return manifest


def render_landing_html(manifest: dict[str, Any]) -> str:
    stat_years = manifest["statutory_years"]
    astro_years = manifest["astronomical_years"]
    stat_range = f"{stat_years[0]}–{stat_years[-1]}" if len(stat_years) > 1 else str(stat_years[0])
    astro_range = f"{astro_years[0]}–{astro_years[-1]}"

    rows_html = []
    for idx, f in enumerate(manifest["feeds"]):
        badge = '<span class="badge">Recommended</span>' if idx == 0 else ""
        url = html.escape(f["url"])
        rows_html.append(
            f"""
        <tr>
          <td>
            <div class="feed-title">{html.escape(f['label'])} {badge}</div>
            <div class="feed-sub">{html.escape(f['cal_name'])}</div>
          </td>
          <td class="num">{f['event_count']}</td>
          <td class="url-cell">
            <code>{url}</code>
          </td>
          <td class="act-cell">
            <button type="button" class="copy-btn" data-url="{url}">Copy URL</button>
          </td>
        </tr>"""
        )

    sources_html = []
    for s in manifest["sources"]["statutory"]:
        sources_html.append(
            f'<li><strong>{s["year"]}</strong> · '
            f'<a href="{html.escape(s["source_url"])}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(s["document_number"])}</a> (published {html.escape(s["published_date"])})</li>'
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>cn-calendar — Official Chinese Calendar ICS Feeds</title>
  <style>
    :root {{
      --bg: #faf9f6;
      --surface: #ffffff;
      --ink: #161616;
      --muted: #5c5a55;
      --line: #e4e1d8;
      --accent: #b83227;
      --accent-soft: #fdf2f0;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #121211;
        --surface: #1b1b19;
        --ink: #f2f0ea;
        --muted: #a19e95;
        --line: #2d2c28;
        --accent: #e06256;
        --accent-soft: #2c1b19;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}
    main {{
      max-width: 920px;
      margin: 0 auto;
      padding: 56px 24px 80px;
    }}
    header {{
      border-bottom: 1px solid var(--line);
      padding-bottom: 24px;
      margin-bottom: 32px;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: 28px;
      font-weight: 650;
      letter-spacing: -0.02em;
    }}
    .lead {{
      margin: 0;
      color: var(--muted);
      font-size: 15px;
      max-width: 68ch;
    }}
    .meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      margin-top: 16px;
      font-size: 13px;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }}
    .meta strong {{ color: var(--ink); }}
    h2 {{
      font-size: 15px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin: 36px 0 14px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
      overflow-x: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}
    th, td {{
      text-align: left;
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      vertical-align: middle;
    }}
    tr:last-child td {{ border-bottom: none; }}
    th {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      font-weight: 600;
    }}
    .num {{
      font-variant-numeric: tabular-nums;
      text-align: right;
      color: var(--muted);
      white-space: nowrap;
    }}
    .feed-title {{ font-weight: 600; }}
    .feed-sub {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
    .badge {{
      display: inline-block;
      font-size: 11px;
      font-weight: 600;
      color: var(--accent);
      background: var(--accent-soft);
      padding: 1px 6px;
      border-radius: 4px;
      margin-left: 6px;
      vertical-align: 1px;
    }}
    .url-cell code {{
      font-family: var(--mono);
      font-size: 12px;
      color: var(--muted);
      word-break: break-all;
    }}
    .act-cell {{ text-align: right; white-space: nowrap; }}
    .copy-btn {{
      appearance: none;
      border: 1px solid var(--line);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 12px;
      font-weight: 550;
      padding: 6px 10px;
      border-radius: 6px;
      cursor: pointer;
      transition: border-color 140ms ease-out, transform 120ms ease-out;
    }}
    .copy-btn:hover {{ border-color: var(--ink); }}
    .copy-btn:active {{ transform: scale(0.97); }}
    .copy-btn.copied {{ border-color: var(--accent); color: var(--accent); }}
    ul {{ padding-left: 18px; margin: 0; font-size: 14px; }}
    li {{ margin-bottom: 6px; }}
    a {{ color: var(--ink); text-underline-offset: 3px; }}
    footer {{
      margin-top: 48px;
      padding-top: 18px;
      border-top: 1px solid var(--line);
      font-size: 13px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .copy-btn {{ transition: none; }}
    }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>cn-calendar</h1>
      <p class="lead">
        RFC 5545 Chinese calendar ICS feeds generated exclusively from primary government and astronomical sources:
        statutory holidays &amp; makeup workdays, traditional lunar festivals, and 24 solar terms — with zero duplication.
      </p>
      <div class="meta">
        <span>Statutory notices: <strong>{stat_range}</strong> (gov.cn)</span>
        <span>Lunar &amp; Solar Terms: <strong>{astro_range}</strong> (HKO)</span>
        <span>Format: <strong>Floating VALUE=DATE</strong> (timezone-agnostic)</span>
      </div>
    </header>

    <h2>Subscription Feeds</h2>
    <div class="card">
      <table>
        <thead>
          <tr>
            <th>Feed</th>
            <th class="num">Events</th>
            <th>ICS URL</th>
            <th class="act-cell">Action</th>
          </tr>
        </thead>
        <tbody>
          {"".join(rows_html)}
        </tbody>
      </table>
    </div>

    <h2>How to Subscribe</h2>
    <ul>
      <li><strong>Google Calendar</strong>: Settings → Add calendar → <em>From URL</em> → paste the copied <code>.ics</code> URL.</li>
      <li><strong>Apple Calendar (iOS / macOS)</strong>: New Calendar Subscription → paste URL.</li>
      <li><strong>Color-coding tip</strong>: Subscribe to <code>rest.ics</code> (green) + <code>work.ics</code> (red) + <code>festivals.ics</code> + <code>solar-terms.ics</code> separately, or subscribe to <code>all.ics</code> for one clean zero-duplication layer.</li>
    </ul>

    <h2>Official Data Provenance</h2>
    <ul>
      {"".join(sources_html)}
      <li><strong>Astronomical Tables ({astro_range})</strong> · <a href="https://www.hko.gov.hk/en/gts/time/calendar/index_files/tindex_e.htm" target="_blank" rel="noopener noreferrer">Hong Kong Observatory Gregorian-Lunar Conversion Tables</a> (UTC+8, GB/T 33661 aligned)</li>
    </ul>

    <footer>
      <span>Maintained by <a href="https://github.com/shanezchang">Shane Chang</a> · MIT License</span>
      <span><a href="https://github.com/shanezchang/cn-calendar">Source on GitHub</a> · <a href="manifest.json">manifest.json</a></span>
    </footer>
  </main>
  <script>
    document.querySelectorAll('.copy-btn').forEach((btn) => {{
      btn.addEventListener('click', async () => {{
        const url = btn.getAttribute('data-url');
        try {{
          await navigator.clipboard.writeText(url);
          btn.textContent = 'Copied';
          btn.classList.add('copied');
          setTimeout(() => {{
            btn.textContent = 'Copy URL';
            btn.classList.remove('copied');
          }}, 1500);
        }} catch {{
          window.prompt('Copy ICS URL:', url);
        }}
      }});
    }});
  </script>
</body>
</html>
"""


def main() -> int:
    manifest = build_all()
    for f in manifest["feeds"]:
        print(f"[built] docs/{f['file']:16s} | {f['event_count']:3d} events | {f['cal_name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
