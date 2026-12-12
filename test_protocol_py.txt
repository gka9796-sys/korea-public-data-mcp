#!/usr/bin/env python3
"""MCP 프로토콜 레벨 통합 테스트 — 실제 stdio 로 서버를 띄우고 클라이언트로 붙는다."""
import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    # 설치된 패키지를 그대로 띄운다. 실행 디렉터리에 server.py 가 있어도
    # 그 파일이 아니라 korea_public_data_mcp.server 가 로드되게 -m 으로 띄운다.
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "korea_public_data_mcp.server"],
        env={**os.environ},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            print("=== 초기화 ===")
            print("server:", init.server_info.name, init.server_info.version)
            print("protocol:", init.protocol_version)

            tools = await session.list_tools()
            print(f"\n=== 도구 {len(tools.tools)}개 ===")
            for t in tools.tools:
                print(f"  - {t.name}: {(t.description or '')[:60]}")

            print("\n=== 호출 테스트 ===")
            for name, args in [
                ("korea_weather", {"city": "군포"}),
                ("korea_air_quality", {"city": "군포"}),
                ("korea_holidays", {"date": "2026-12-25"}),
                ("korea_exchange_rate", {"currency": "USD", "limit": 3}),
                ("korea_base_rate", {"limit": 3}),
                ("korea_stat_search", {"preset": "소비자물가지수", "limit": 3}),
                ("korea_key_indicators", {"limit": 3}),
                ("korea_stat_catalog", {"stat_code": "731Y001", "limit": 2}),
            ]:
                res = await session.call_tool(name, args)
                txt = res.content[0].text if res.content else "(empty)"
                head = txt.replace("\n", " ")[:150]
                print(f"  [{name}] isError={res.is_error} -> {head}")


if __name__ == "__main__":
    asyncio.run(main())
