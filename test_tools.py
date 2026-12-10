#!/usr/bin/env python3
"""MCP 서버 도구를 직접 호출해 검증한다 (서버 띄우지 않음)."""
import asyncio
import sys

sys.path.insert(0, ".")

import server  # noqa: E402


async def run(label: str, fn, **kw) -> None:
    print(f"\n{'='*64}\n### {label}")
    try:
        out = fn(**kw)
        if hasattr(out, "__await__"):
            out = await out
        print(out[:900])
    except Exception as e:  # noqa: BLE001
        print(f"!! {type(e).__name__}: {e}")


async def main() -> None:
    await run("날씨 - 군포", server.korea_weather, city="군포")
    await run("미세먼지 - 군포", server.korea_air_quality, city="군포")
    await run("공휴일 - 2026-12-25", server.korea_holidays, date="2026-12-25")
    await run("공휴일 - 2026년", server.korea_holidays, year=2026)
    await run("환율 USD", server.korea_exchange_rate, currency="USD", limit=5)
    await run("기준금리", server.korea_base_rate, limit=5)
    await run("ECOS 소비자물가", server.korea_stat_search, preset="소비자물가지수", limit=5)
    await run("잘못된 도시", server.korea_weather, city="없는도시")


if __name__ == "__main__":
    asyncio.run(main())
