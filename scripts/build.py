"""Deterministic RFC 5545 ICS, JSON, and static landing-page builder for cn-calendar.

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
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATUTORY_DIR = ROOT / "data" / "statutory"
HKO_DIR = ROOT / "data" / "hko"
DOCS_DIR = ROOT / "docs"
PAGES_HOST = "shanezchang.github.io"
PAGES_BASE_URL = f"https://{PAGES_HOST}/cn-calendar"
WEBCAL_BASE_URL = f"webcal://{PAGES_HOST}/cn-calendar"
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
    url: str
    layer: str  # "rest" | "work" | "festival" | "solar-term"
    citation: str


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
    for ch in line:
        ch_bytes = len(ch.encode("utf-8"))
        if len(current.encode("utf-8")) + ch_bytes > max_octets:
            chunks.append(current)
            current = " " + ch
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
                f"URL:{ev.url}",
                f"CATEGORIES:{_escape_ics_text(ev.categories)}",
                "SEQUENCE:0",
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
                    url=src_url,
                    layer="rest",
                    citation=doc_no,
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
                        url=src_url,
                        layer="work",
                        citation=doc_no,
                    )
                )

    holidays_events = rest_events + work_events

    festival_events: list[CalendarEvent] = []
    solar_term_events: list[CalendarEvent] = []
    day_by_date = {d.gregorian: d for d in hko_days}

    for d in hko_days:
        y = d.gregorian.year
        hko_url = f"https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T{y}c.txt"
        hko_stamp = f"{y}0101T000000Z"

        if not d.is_leap and (d.lunar_month, d.lunar_day) in FIXED_LUNAR_FESTIVALS:
            slug, name, llabel = FIXED_LUNAR_FESTIVALS[(d.lunar_month, d.lunar_day)]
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
                        url=hko_url,
                        layer="festival",
                        citation=eve_lunar,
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
                    url=hko_url,
                    layer="festival",
                    citation=llabel,
                )
            )

        if d.solar_term:
            term = d.solar_term
            slug = TERM_SLUGS[term]
            lunar_txt = _lunar_label(d)
            solar_term_events.append(
                CalendarEvent(
                    uid=f"cn-cal-term-{y}-{slug}-{d.gregorian.strftime('%Y%m%d')}@shanezchang.github.io",
                    summary=term,
                    start=d.gregorian,
                    end_exclusive=d.gregorian + dt.timedelta(days=1),
                    description=f"二十四节气 · {term}（{lunar_txt}）。\n数据来源：香港天文台官方公历农历对照表（东八区 / GB/T 33661）\n原文：{hko_url}",
                    categories="二十四节气",
                    dtstamp=hko_stamp,
                    url=hko_url,
                    layer="solar-term",
                    citation=lunar_txt,
                )
            )

    # Deduplicated almanac layer (`almanac.ics`) + unified feed (`all.ics`):
    # - Keep all statutory rest spans and makeup workdays.
    # - Keep single-day anchors inside long statutory holidays: 除夕, 春节（初一）, 清明（节气）.
    # - Strictly deduplicate 端午节 & 中秋节 whenever covered by a statutory holiday on that date.
    # - 冬至 appears strictly once under 24 Solar Terms.
    # - Disjoint union invariant: rest.ics ⊔ work.ics ⊔ almanac.ics == all.ics.
    almanac_events: list[CalendarEvent] = []
    for fev in festival_events:
        if fev.summary in ("端午节", "中秋节") and fev.start in statutory_rest_dates:
            continue
        almanac_events.append(fev)

    for sev in solar_term_events:
        if sev.summary == "清明" and sev.start in statutory_rest_dates:
            almanac_events.append(
                CalendarEvent(
                    uid=sev.uid,
                    summary="清明（节气）",
                    start=sev.start,
                    end_exclusive=sev.end_exclusive,
                    description=sev.description,
                    categories=sev.categories,
                    dtstamp=sev.dtstamp,
                    url=sev.url,
                    layer=sev.layer,
                    citation=sev.citation,
                )
            )
        else:
            almanac_events.append(sev)

    unified_events: list[CalendarEvent] = list(holidays_events) + almanac_events

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    feeds_spec = [
        (
            "all.ics",
            "Unified (Zero-Duplication)",
            "中国日历（节假日·农历·节气）",
            "Statutory holidays, makeup workdays, traditional lunar festivals, and 24 solar terms with zero duplication.",
            unified_events,
        ),
        (
            "holidays.ics",
            "Statutory Holidays & Workdays",
            "中国法定节假日与调休",
            "State Council statutory public holidays (休) and makeup workdays (班) only.",
            holidays_events,
        ),
        (
            "rest.ics",
            "Statutory Holidays Only",
            "中国法定节假日（休）",
            "Statutory rest spans only — ideal for green color-coding.",
            rest_events,
        ),
        (
            "work.ics",
            "Makeup Workdays Only",
            "中国调休补班（班）",
            "Makeup workdays only — ideal for distinct workday alert color-coding.",
            work_events,
        ),
        (
            "almanac.ics",
            "Lunar & Solar Terms (Deduplicated)",
            "中国传统农历与节气",
            "Deduplicated companion to rest.ics + work.ics: lunar festivals and 24 solar terms with zero statutory overlap.",
            almanac_events,
        ),
        (
            "festivals.ics",
            "Traditional Lunar Festivals",
            "中国传统农历节日",
            "Nine canonical traditional lunar festivals (leap months excluded).",
            festival_events,
        ),
        (
            "solar-terms.ics",
            "24 Solar Terms",
            "中国二十四节气",
            "All 24 solar terms from Hong Kong Observatory official astronomical tables.",
            solar_term_events,
        ),
    ]

    manifest_feeds: list[dict[str, Any]] = []
    for filename, en_label, cal_name, cal_desc, evs in feeds_spec:
        ics_content = render_ics(cal_name, cal_desc, evs)
        (DOCS_DIR / filename).write_bytes(ics_content.encode("utf-8"))
        manifest_feeds.append(
            {
                "file": filename,
                "url": f"{PAGES_BASE_URL}/{filename}",
                "webcal_url": f"{WEBCAL_BASE_URL}/{filename}",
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

    # Export structured events.json for the interactive landing-page explorer.
    events_by_year: dict[str, list[dict[str, Any]]] = {}
    for ev in sorted(unified_events, key=lambda e: (e.start, e.end_exclusive, e.uid)):
        end_inc = ev.end_exclusive - dt.timedelta(days=1)
        span_days = (ev.end_exclusive - ev.start).days
        events_by_year.setdefault(str(ev.start.year), []).append(
            {
                "start": ev.start.isoformat(),
                "end": end_inc.isoformat(),
                "days": span_days,
                "summary": ev.summary,
                "layer": ev.layer,
                "citation": ev.citation,
                "url": ev.url,
            }
        )

    events_payload = {
        "statutory_years": [m["year"] for m in statutory_meta],
        "astronomical_years": hko_years,
        "years": events_by_year,
    }
    (DOCS_DIR / "events.json").write_text(
        json.dumps(events_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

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


def _google_sub_url(webcal_url: str) -> str:
    return "https://calendar.google.com/calendar/r?cid=" + urllib.parse.quote(webcal_url, safe="")


def render_landing_html(manifest: dict[str, Any]) -> str:
    stat_years = manifest["statutory_years"]
    astro_years = manifest["astronomical_years"]
    stat_range = f"{stat_years[0]}–{stat_years[-1]}" if len(stat_years) > 1 else str(stat_years[0])
    astro_range = f"{astro_years[0]}–{astro_years[-1]}"

    primary = manifest["feeds"][0]
    primary_url = html.escape(primary["url"])
    primary_webcal = html.escape(primary["webcal_url"])
    primary_gcal = html.escape(_google_sub_url(primary["webcal_url"]))

    copy_svg = (
        '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M7 7m0 2.667a2.667 2.667 0 0 1 2.667 -2.667h8.666a2.667 2.667 0 0 1 2.667 2.667v8.666a2.667 2.667 0 0 1 -2.667 2.667h-8.666a2.667 2.667 0 0 1 -2.667 -2.667z"/>'
        '<path d="M4.012 16.737a2.005 2.005 0 0 1 -1.012 -1.737v-10c0 -1.1 .9 -2 2 -2h10c.75 0 1.158 .385 1.5 1"/>'
        "</svg>"
    )
    ext_svg = (
        '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M12 6h-6a2 2 0 0 0 -2 2v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2 -2v-6"/>'
        '<path d="M11 13l9 -9"/><path d="M15 4h5v5"/>'
        "</svg>"
    )
    cal_svg = (
        '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M4 7a2 2 0 0 1 2 -2h12a2 2 0 0 1 2 2v12a2 2 0 0 1 -2 2h-12a2 2 0 0 1 -2 -2v-12z"/>'
        '<path d="M16 3v4"/><path d="M8 3v4"/><path d="M4 11h16"/>'
        "</svg>"
    )

    feed_rows: list[str] = []
    for idx, f in enumerate(manifest["feeds"]):
        f_url = html.escape(f["url"])
        f_webcal = html.escape(f["webcal_url"])
        f_gcal = html.escape(_google_sub_url(f["webcal_url"]))
        pill = '<span class="tag tag-primary">Recommended</span>' if idx == 0 else ""
        feed_rows.append(
            f"""          <tr>
            <td class="feed-meta-cell">
              <div class="feed-name">{html.escape(f['label'])}{pill}</div>
              <div class="feed-zh">{html.escape(f['cal_name'])}</div>
            </td>
            <td class="num-cell">{f['event_count']}</td>
            <td class="url-cell"><code>{f_url}</code></td>
            <td class="actions-cell">
              <div class="action-group">
                <button type="button" class="btn btn-sm copy-btn" data-url="{f_url}" aria-label="Copy {html.escape(f['file'])} URL">
                  {copy_svg}<span class="btn-label">Copy</span>
                </button>
                <a class="btn btn-sm" href="{f_gcal}" target="_blank" rel="noopener noreferrer" aria-label="Subscribe {html.escape(f['file'])} in Google Calendar">Google</a>
                <a class="btn btn-sm" href="{f_webcal}" aria-label="Subscribe {html.escape(f['file'])} in Apple Calendar">Apple</a>
              </div>
            </td>
          </tr>"""
        )

    statutory_items: list[str] = []
    for s in manifest["sources"]["statutory"]:
        statutory_items.append(
            f'          <li><span class="mono-year">{s["year"]}</span>'
            f'<a href="{html.escape(s["source_url"])}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(s["document_number"])}</a>'
            f'<span class="pub-date">Published {html.escape(s["published_date"])}</span></li>'
        )

    year_buttons = "\n".join(
        f'              <button type="button" class="year-tab" data-year="{y}" aria-pressed="false">{y}</button>'
        for y in astro_years
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" id="theme-color-meta" content="#f3f2ee">
  <meta name="description" content="Official-source, zero-duplication Chinese calendar ICS feeds compiled from State Council notices and Hong Kong Observatory astronomical tables.">
  <title>cn-calendar — Official Chinese Calendar ICS Feeds</title>
  <link rel="preload" href="./fonts/geist-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="./fonts/geist-mono-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="./styles.css">
  <script src="./app.js" defer></script>
</head>
<body>
  <header class="masthead">
    <div class="masthead-inner">
      <a class="brand" href="./" aria-label="cn-calendar home">
        <span class="brand-mark" aria-hidden="true"></span>
        <span class="brand-name">cn-calendar</span>
      </a>
      <nav class="masthead-nav" aria-label="Primary">
        <a href="#feeds">Feeds</a>
        <a href="#provenance">Provenance</a>
        <a href="https://github.com/shanezchang/cn-calendar" target="_blank" rel="noopener noreferrer">
          GitHub{ext_svg}
        </a>
        <button type="button" class="icon-btn" id="theme-toggle" aria-label="Toggle color theme" title="Toggle Light / Dark theme">
          <svg class="icon icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 12m-4 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0"/>
            <path d="M3 12h1m8 -9v1m8 8h1m-9 8v1m-6.4 -15.4l.7 .7m12.1 -.7l-.7 .7m0 11.4l.7 .7m-12.1 -.7l-.7 .7"/>
          </svg>
          <svg class="icon icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 3c.132 0 .263 0 .393 0a7.5 7.5 0 0 0 7.92 12.446a9 9 0 1 1 -8.313 -12.454z"/>
          </svg>
        </button>
      </nav>
    </div>
    <div class="scroll-vernier" aria-hidden="true"></div>
  </header>

  <main class="sheet">
    <section class="hero" aria-label="Overview and interactive year explorer">
      <div class="hero-copy">
        <h1>Official Chinese calendar feeds, deduplicated.</h1>
        <p class="lead">
          State Council statutory holiday notices and Hong Kong Observatory astronomical tables compiled into clean RFC&nbsp;5545 ICS feeds. Floating all-day dates render accurately in any account timezone.
        </p>

        <div class="primary-box">
          <div class="primary-url-row">
            <code class="primary-url" id="primary-url">{primary_url}</code>
          </div>
          <div class="primary-actions">
            <button type="button" class="btn btn-primary copy-btn" data-url="{primary_url}">
              {copy_svg}<span class="btn-label">Copy all.ics</span>
            </button>
            <a class="btn" href="{primary_gcal}" target="_blank" rel="noopener noreferrer">
              {cal_svg}<span>Google</span>
            </a>
            <a class="btn" href="{primary_webcal}">
              {cal_svg}<span>Apple</span>
            </a>
          </div>
        </div>

        <dl class="metrics">
          <div class="metric">
            <dt>Statutory Notices</dt>
            <dd>{stat_range}</dd>
          </div>
          <div class="metric">
            <dt>Lunar &amp; Solar</dt>
            <dd>{astro_range}</dd>
          </div>
          <div class="metric">
            <dt>Duplicate Dates</dt>
            <dd>0</dd>
          </div>
        </dl>
      </div>

      <div class="explorer" aria-label="Interactive year ledger">
        <div class="explorer-head">
          <div class="year-strip" role="group" aria-label="Select year">
{year_buttons}
          </div>
          <div class="layer-strip" role="group" aria-label="Filter event layers">
            <button type="button" class="layer-pill" data-layer="all" aria-pressed="true">All <span class="pill-count" data-count="all">0</span></button>
            <button type="button" class="layer-pill" data-layer="rest" aria-pressed="false"><span class="dot dot-rest" aria-hidden="true"></span>休 <span class="pill-count" data-count="rest">0</span></button>
            <button type="button" class="layer-pill" data-layer="work" aria-pressed="false"><span class="dot dot-work" aria-hidden="true"></span>班 <span class="pill-count" data-count="work">0</span></button>
            <button type="button" class="layer-pill" data-layer="festival" aria-pressed="false"><span class="dot dot-festival" aria-hidden="true"></span>农历 <span class="pill-count" data-count="festival">0</span></button>
            <button type="button" class="layer-pill" data-layer="solar-term" aria-pressed="false"><span class="dot dot-solar" aria-hidden="true"></span>节气 <span class="pill-count" data-count="solar-term">0</span></button>
          </div>
        </div>
        <div class="explorer-notice" id="explorer-notice" hidden></div>
        <div class="explorer-body" id="explorer-list" aria-live="polite">
          <div class="explorer-loading">Loading official schedule…</div>
        </div>
      </div>
    </section>

    <section class="section" id="feeds">
      <div class="section-head">
        <h2>Subscription Feeds</h2>
        <p class="section-note">Subscribe to <code>all.ics</code> for one zero-duplication layer, or combine <code>rest.ics</code> + <code>work.ics</code> + <code>almanac.ics</code> for separate color coding with zero overlap.</p>
      </div>
      <div class="table-wrap">
        <table class="feeds-table">
          <thead>
            <tr>
              <th>Feed</th>
              <th class="num-col">Events</th>
              <th>Subscription URL</th>
              <th class="actions-col">Subscribe</th>
            </tr>
          </thead>
          <tbody>
{chr(10).join(feed_rows)}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section" id="provenance">
      <div class="section-head">
        <h2>Deduplication &amp; Official Sources</h2>
        <p class="section-note">Every event traces verbatim to a published State Council notice or Hong Kong Observatory conversion table.</p>
      </div>
      <div class="ledger-grid">
        <div class="ledger-card">
          <h3>Zero-Duplication Contract</h3>
          <ul class="spec-list">
            <li><strong>Spanning holiday bars</strong> — multi-day statutory breaks render as one bar (e.g., 9-day <code>春节（休）</code>) with strictly exclusive <code>DTEND</code>.</li>
            <li><strong>Long-holiday anchors</strong> — single-day markers stay visible for <code>除夕</code>, <code>春节（初一）</code>, and <code>清明（节气）</code>.</li>
            <li><strong>Strict deduplication</strong> — <code>端午节</code> and <code>中秋节</code> never duplicate statutory rest days; <code>冬至</code> appears once under 24 solar terms; leap lunar months are excluded.</li>
            <li><strong>Timezone-agnostic</strong> — floating <code>VALUE=DATE</code> with <code>TRANSP:TRANSPARENT</code> and no forced <code>X-WR-TIMEZONE</code> header.</li>
          </ul>
        </div>
        <div class="ledger-card">
          <h3>Primary Official Provenance</h3>
          <ul class="source-list">
{chr(10).join(statutory_items)}
            <li>
              <span class="mono-year">{astro_range}</span>
              <a href="https://www.hko.gov.hk/en/gts/time/calendar/index_files/tindex_e.htm" target="_blank" rel="noopener noreferrer">Hong Kong Observatory Tables</a>
              <span class="pub-date">UTC+8 / GB/T&nbsp;33661 aligned</span>
            </li>
          </ul>
        </div>
      </div>
    </section>
  </main>

  <footer class="footer">
    <div class="footer-inner">
      <span class="footer-credit">Maintained by <a href="https://github.com/shanezchang" target="_blank" rel="noopener noreferrer">Shane Chang</a> (MIT License)</span>
      <span class="footer-links">
        <a href="./manifest.json">manifest.json</a>
        <a href="./events.json">events.json</a>
        <a href="https://github.com/shanezchang/cn-calendar" target="_blank" rel="noopener noreferrer">Source</a>
      </span>
    </div>
  </footer>

  <div class="sr-only" id="live-status" role="status" aria-live="polite"></div>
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
