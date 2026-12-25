"""Verify statutory JSON files against live www.gov.cn notices and probe for next year's notice."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
STATUTORY_DIR = ROOT / "data" / "statutory"
GOV_SEARCH_API = "https://sousuo.www.gov.cn/search-gov/data"
CHROME_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _http_get(url: str, referer: str | None = None, timeout: float = 20.0) -> str:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    headers = {
        "User-Agent": CHROME_UA,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def verify_statutory_file(path: Path) -> None:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    url = data["source_url"]
    doc_no = data["document_number"]
    html_text = _http_get(url)
    plain = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", html_text))
    if doc_no not in plain:
        raise RuntimeError(f"{path.name}: document number '{doc_no}' not found at {url}")
    for item in data["holidays"]:
        expected_note = re.sub(r"\s+", "", item["note"])
        if expected_note not in plain:
            raise RuntimeError(
                f"{path.name}: clause for '{item['name']}' did not match official gov.cn page {url}"
            )
    print(f"[verified] {path.name} matches {doc_no} ({url})")


def probe_next_year(year: int) -> dict[str, Any] | None:
    query = f"{year}年部分节假日安排的通知"
    params = urllib.parse.urlencode(
        {
            "t": "zhengcelibrary_gw",
            "p": "1",
            "n": "5",
            "q": query,
        }
    )
    raw = _http_get(f"{GOV_SEARCH_API}?{params}", referer="https://sousuo.www.gov.cn/")
    parsed = json.loads(raw)
    search_vo = parsed.get("searchVO") or {}
    cat_map = search_vo.get("catMap") or {}
    gongwen = cat_map.get("gongwen") or {}
    rows = gongwen.get("listVO") or search_vo.get("listVO") or []

    for row in rows:
        if not isinstance(row, dict):
            continue
        title = re.sub(r"<[^>]+>", "", str(row.get("title") or "")).strip()
        if f"{year}年部分节假日安排的通知" in title and "国务院办公厅" in title:
            return {
                "year": year,
                "title": title,
                "url": row.get("url"),
                "pubtime": row.get("pubtimeStr"),
                "pcode": row.get("pcode"),
            }
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify or probe State Council holiday notices on gov.cn.")
    parser.add_argument("--verify", action="store_true", help="Verify all data/statutory/*.json against live gov.cn")
    parser.add_argument("--probe-year", type=int, default=None, help="Check if gov.cn published notice for YEAR")
    parser.add_argument("--force", action="store_true", help="Probe gov.cn even if local JSON already exists")
    args = parser.parse_args(argv)

    if args.verify:
        for path in sorted(STATUTORY_DIR.glob("*.json")):
            verify_statutory_file(path)

    if args.probe_year is not None:
        if not args.force and (STATUTORY_DIR / f"{args.probe_year}.json").exists():
            print(f"[already-present] data/statutory/{args.probe_year}.json already exists.")
            return 0
        found = probe_next_year(args.probe_year)
        if found:
            print(json.dumps({"found": True, **found}, ensure_ascii=False, indent=2))
            return 2 if not args.force else 0
        print(json.dumps({"found": False, "year": args.probe_year}, ensure_ascii=False))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
