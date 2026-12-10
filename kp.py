#!/usr/bin/env python3
"""
korea-public-data-mcp CLI 래퍼

MCP 클라이언트 없이도 셸에서 바로 쓴다. 키링이 아침 브리핑·조사에 쓰는 경로.

사용:
  kp weather 군포
  kp air 군포
  kp holiday 2026-12-25
  kp holiday --year 2027
  kp fx USD --limit 7
  kp rate --limit 5
  kp stat 소비자물가지수 --limit 6
  kp key --limit 20
  kp catalog --stat-code 731Y001
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import server  # noqa: E402


def _out(v) -> None:
    if hasattr(v, "__await__"):
        v = asyncio.run(v)
    if isinstance(v, str):
        try:
            print(json.dumps(json.loads(v), ensure_ascii=False, indent=2))
            return
        except json.JSONDecodeError:
            pass
    print(v)


def main() -> None:
    p = argparse.ArgumentParser(prog="kp", description="한국 공공데이터 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    w = sub.add_parser("weather", help="현재 날씨 + 예보")
    w.add_argument("city", nargs="?", default="서울")

    a = sub.add_parser("air", help="미세먼지")
    a.add_argument("city", nargs="?", default="서울")

    h = sub.add_parser("holiday", help="공휴일")
    h.add_argument("date", nargs="?", help="YYYY-MM-DD (생략하면 연도 목록)")
    h.add_argument("--year", type=int)

    f = sub.add_parser("fx", help="환율")
    f.add_argument("currency", nargs="?", default="USD", choices=["USD", "JPY", "EUR", "CNY"])
    f.add_argument("--start")
    f.add_argument("--end")
    f.add_argument("--limit", type=int, default=7)

    r = sub.add_parser("rate", help="기준금리")
    r.add_argument("--start")
    r.add_argument("--end")
    r.add_argument("--limit", type=int, default=7)

    k = sub.add_parser("key", help="한국은행 주요지표 100선")
    k.add_argument("--limit", type=int, default=20)

    c = sub.add_parser("catalog", help="ECOS 통계표·항목 찾기")
    c.add_argument("--stat-code", help="통계코드. 넣으면 그 통계표의 항목 목록")
    c.add_argument("--limit", type=int, default=20)

    s = sub.add_parser("stat", help="ECOS 통계 (preset 또는 코드)")
    s.add_argument("preset", nargs="?")
    s.add_argument("--stat-code")
    s.add_argument("--cycle")
    s.add_argument("--item-code")
    s.add_argument("--start")
    s.add_argument("--end")
    s.add_argument("--limit", type=int, default=7)

    args = p.parse_args()

    if args.cmd == "weather":
        _out(server.korea_weather(city=args.city))
    elif args.cmd == "air":
        _out(server.korea_air_quality(city=args.city))
    elif args.cmd == "holiday":
        _out(server.korea_holidays(year=args.year, date=args.date))
    elif args.cmd == "fx":
        _out(server.korea_exchange_rate(
            currency=args.currency, start=args.start, end=args.end, limit=args.limit))
    elif args.cmd == "rate":
        _out(server.korea_base_rate(start=args.start, end=args.end, limit=args.limit))
    elif args.cmd == "key":
        _out(server.korea_key_indicators(limit=args.limit))
    elif args.cmd == "catalog":
        _out(server.korea_stat_catalog(stat_code=args.stat_code, limit=args.limit))
    elif args.cmd == "stat":
        _out(server.korea_stat_search(
            preset=args.preset, stat_code=args.stat_code, cycle=args.cycle,
            item_code=args.item_code, start=args.start, end=args.end, limit=args.limit))


if __name__ == "__main__":
    main()
