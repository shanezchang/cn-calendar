"""Fetch official Hong Kong Observatory Gregorian-Lunar calendar tables (UTC+8, GB/T 33661 aligned)."""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HKO_DIR = ROOT / "data" / "hko"
HKO_URL_TEMPLATE = "https://www.hko.gov.hk/tc/gts/time/calendar/text/files/T{year}c.txt"


def fetch_year(year: int, force: bool = False) -> Path:
    HKO_DIR.mkdir(parents=True, exist_ok=True)
    dest = HKO_DIR / f"T{year}c.txt"
    if dest.exists() and not force:
        return dest

    url = HKO_URL_TEMPLATE.format(year=year)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    req = urllib.request.Request(url, headers={"User-Agent": "cn-calendar/1.0"})
    with opener.open(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8-sig")

    if f"{year}年1月1日" not in raw:
        raise RuntimeError(f"Unexpected HKO table content for {year} from {url}")

    normalized = raw.replace("\r\n", "\n").replace("\r", "\n").strip() + "\n"
    dest.write_text(normalized, encoding="utf-8")
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch official Hong Kong Observatory calendar tables.")
    parser.add_argument("--start", type=int, default=2025)
    parser.add_argument("--end", type=int, default=2035)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    for year in range(args.start, args.end + 1):
        path = fetch_year(year, force=args.force)
        print(f"[ok] {year} -> {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
