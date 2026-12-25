"""Verify existing statutory JSON files against live www.gov.cn notices and probe for next year's notice."""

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


def _http_get(url: str, timeout: float = 20.0) -> str:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler())
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; cn-calendar/1.0; +https://github.com/shanezchang/cn-calendar)",
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        },
    )
    with opener.open(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def verify_statutory_file(path: Path) -> None:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    url = data["source_url"]
    doc_no = data["document_number"]
    html = _http_get(url)
    plain = re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", html))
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
    query = f"国务院办公厅关于{year}年部分节假日安排的通知"
    params = urllib.parse.urlencode(
        {
            "t": "zhengcelibrary_gw",
            "p": "1",
            "n": "5",
            "q": query,
            "pcodeJiguan": "国办发明电",
        }
    )
    raw = _http_get(f"{GOV_SEARCH_API}?{params}")
    parsed = json.loads(raw)
    rows = (
        parsed.get("searchVO", {})
        .get("catMap", {})
        .get("gongwen", {})
        .get("listVO", [])
    )
    for row in rows:
        title = re.sub(r"<[^>]+>", "", str(row.get("title") or "")).strip()
        if f"{year}年部分节假日安排的通知" in title:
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
    args = parser.parse_args(argv)

    if args.verify:
        for path in sorted(STATUTORY_DIR.glob("*.json")):
            verify_statutory_file(path)

    if args.probe_year is not None:
        if (STATUTORY_DIR / f"{args.probe_year}.json").exists():
            print(f"[already-present] data/statutory/{args.probe_year}.json already exists.")
            return 0
        found = probe_next_year(args.probe_year)
        if found:
            print(json.dumps({"found": True, **found}, ensure_ascii=False, indent=2))
            return 2  # Signal to CI that a new official notice is available
        print(json.dumps({"found": False, "year": args.probe_year}, ensure_ascii=False))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
