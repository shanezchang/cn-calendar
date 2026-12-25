"""Strict RFC 5545, astronomical accuracy, provenance, and zero-duplication tests for cn-calendar."""

from __future__ import annotations

import datetime as dt
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build  # noqa: E402


def parse_ics_events(raw_bytes: bytes) -> list[dict[str, str]]:
    text = raw_bytes.decode("utf-8")
    if "\n" in text.replace("\r\n", ""):
        raise AssertionError("ICS file contains bare LF line endings (must be CRLF).")
    for idx, line in enumerate(text.split("\r\n"), start=1):
        if len(line.encode("utf-8")) > 75:
            raise AssertionError(f"Line {idx} exceeds RFC 5545 75-octet limit: {line!r}")

    unfolded = text.replace("\r\n ", "")
    events: list[dict[str, str]] = []
    cur: dict[str, str] | None = None
    for line in unfolded.split("\r\n"):
        if line == "BEGIN:VEVENT":
            cur = {}
        elif line == "END:VEVENT":
            assert cur is not None
            events.append(cur)
            cur = None
        elif cur is not None and ":" in line:
            k, v = line.split(":", 1)
            cur[k] = v
    return events


class TestCnCalendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = build.build_all()

    def test_all_ics_strict_rfc5545_and_timezone_hygiene(self) -> None:
        for feed in self.manifest["feeds"]:
            path = build.DOCS_DIR / feed["file"]
            raw = path.read_bytes()
            text = raw.decode("utf-8")
            self.assertNotIn("X-WR-TIMEZONE", text)
            self.assertNotIn("Asia/Shanghai", text)

            events = parse_ics_events(raw)
            self.assertEqual(len(events), feed["event_count"])
            uids = set()
            for ev in events:
                self.assertIn("UID", ev)
                self.assertNotIn(ev["UID"], uids)
                uids.add(ev["UID"])
                self.assertEqual(ev.get("TRANSP"), "TRANSPARENT")
                self.assertEqual(ev.get("SEQUENCE"), "0")
                self.assertTrue(ev.get("URL", "").startswith("https://"), f"Missing source URL in {ev}")
                start = dt.datetime.strptime(ev["DTSTART;VALUE=DATE"], "%Y%m%d").date()
                end = dt.datetime.strptime(ev["DTEND;VALUE=DATE"], "%Y%m%d").date()
                self.assertGreater(end, start, f"0-day or inverted event in {feed['file']}: {ev}")

    def test_24_solar_terms_every_year_2025_to_2035(self) -> None:
        events = parse_ics_events((build.DOCS_DIR / "solar-terms.ics").read_bytes())
        by_year: dict[int, list[str]] = {}
        for ev in events:
            y = int(ev["DTSTART;VALUE=DATE"][:4])
            by_year.setdefault(y, []).append(ev["SUMMARY"])

        expected_terms = set(build.TERM_SLUGS.keys())
        self.assertEqual(len(expected_terms), 24)
        for y in range(2025, 2036):
            self.assertEqual(len(by_year.get(y, [])), 24, f"Year {y} should have exactly 24 solar terms")
            self.assertEqual(set(by_year[y]), expected_terms)

    def test_lunar_festivals_no_leap_duplication_and_exact_dates(self) -> None:
        events = parse_ics_events((build.DOCS_DIR / "festivals.ics").read_bytes())
        pairs = {(ev["DTSTART;VALUE=DATE"], ev["SUMMARY"]) for ev in events}

        self.assertIn(("20250107", "腊八节"), pairs)
        self.assertIn(("20250128", "除夕"), pairs)
        self.assertIn(("20250129", "春节（初一）"), pairs)
        self.assertIn(("20260126", "腊八节"), pairs)
        self.assertIn(("20260216", "除夕"), pairs)
        self.assertIn(("20260217", "春节（初一）"), pairs)
        self.assertIn(("20270115", "腊八节"), pairs)
        self.assertIn(("20270205", "除夕"), pairs)
        self.assertIn(("20270206", "春节（初一）"), pairs)
        self.assertIn(("20270609", "端午节"), pairs)
        self.assertIn(("20270915", "中秋节"), pairs)

        self.assertFalse(any(ev["SUMMARY"] == "冬至" for ev in events))

        by_year_name: dict[tuple[int, str], int] = {}
        for ev in events:
            key = (int(ev["DTSTART;VALUE=DATE"][:4]), ev["SUMMARY"])
            by_year_name[key] = by_year_name.get(key, 0) + 1
        for (y, name), count in by_year_name.items():
            if name != "腊八节":
                self.assertEqual(count, 1, f"Unexpected count {count} for {y} {name}")

    def test_unified_zero_duplication_rules_2025_2026_2027(self) -> None:
        events = parse_ics_events((build.DOCS_DIR / "all.ics").read_bytes())

        def by_date_for(prefix: str) -> dict[str, list[str]]:
            out: dict[str, list[str]] = {}
            for ev in events:
                if ev["DTSTART;VALUE=DATE"].startswith(prefix):
                    out.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])
            return out

        d25 = by_date_for("2025")
        self.assertEqual(d25["20250531"], ["端午节（休）"])
        self.assertNotIn("20251006", d25)  # Covered inside Oct 1-8 combined National/Mid-Autumn holiday
        self.assertEqual(sorted(d25["20250128"]), sorted(["春节（休）", "除夕"]))
        self.assertEqual(d25["20250129"], ["春节（初一）"])
        self.assertEqual(sorted(d25["20250404"]), sorted(["清明节（休）", "清明（节气）"]))

        d26 = by_date_for("2026")
        self.assertEqual(d26["20260619"], ["端午节（休）"])
        self.assertEqual(d26["20260925"], ["中秋节（休）"])
        self.assertEqual(d26["20260405"], ["清明（节气）"])
        self.assertEqual(d26["20260216"], ["除夕"])
        self.assertEqual(d26["20260217"], ["春节（初一）"])

        d27 = by_date_for("2027")
        self.assertEqual(d27["20270609"], ["端午节（休）"])
        self.assertEqual(d27["20270915"], ["中秋节（休）"])
        self.assertEqual(d27["20271222"], ["冬至"])
        self.assertEqual(sorted(d27["20270205"]), sorted(["春节（休）", "除夕"]))
        self.assertEqual(d27["20270206"], ["春节（初一）"])
        self.assertEqual(d27["20270405"], ["清明（节气）"])
        self.assertEqual(d27["20270403"], ["清明节（休）"])

        work_2027 = [
            ev["DTSTART;VALUE=DATE"]
            for ev in events
            if ev["DTSTART;VALUE=DATE"].startswith("2027") and ev["SUMMARY"].endswith("（班）")
        ]
        self.assertEqual(
            sorted(work_2027),
            ["20270131", "20270214", "20270508", "20270926", "20271009"],
        )

    def test_events_json_matches_all_ics_count(self) -> None:
        all_evs = parse_ics_events((build.DOCS_DIR / "all.ics").read_bytes())
        data = json.loads((build.DOCS_DIR / "events.json").read_text(encoding="utf-8"))
        total = sum(len(v) for v in data["years"].values())
        self.assertEqual(total, len(all_evs))
        self.assertEqual(data["astronomical_years"], list(range(2025, 2036)))

    def test_three_layer_split_is_exact_disjoint_partition_of_all_ics(self) -> None:
        def sigs(name: str) -> set[tuple[str, str, str, str]]:
            evs = parse_ics_events((build.DOCS_DIR / name).read_bytes())
            return {(e["UID"], e["DTSTART;VALUE=DATE"], e["DTEND;VALUE=DATE"], e["SUMMARY"]) for e in evs}

        all_set = sigs("all.ics")
        rest_set = sigs("rest.ics")
        work_set = sigs("work.ics")
        almanac_set = sigs("almanac.ics")

        self.assertTrue(rest_set.isdisjoint(work_set))
        self.assertTrue(rest_set.isdisjoint(almanac_set))
        self.assertTrue(work_set.isdisjoint(almanac_set))
        self.assertEqual(rest_set | work_set | almanac_set, all_set)


if __name__ == "__main__":
    unittest.main()
