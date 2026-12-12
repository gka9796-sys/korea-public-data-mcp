#!/usr/bin/env python3
"""
korea-public-data-mcp — 한국 공공데이터 MCP 서버

API 키 없이 바로 쓸 수 있는 한국 공공 API만 모았다.
키가 필요한 서비스(기상청·공휴일 공공API·법제처)는 제외했고,
실제 호출로 동작을 확인한 것만 넣었다.

도구:
  korea_weather          현재 날씨 + 오늘/내일 예보 (Open-Meteo)
  korea_air_quality      미세먼지·초미세먼지 (Open-Meteo Air Quality)
  korea_holidays         공휴일 목록 (음력·대체공휴일 반영)
  korea_exchange_rate    주요 환율 매매기준율 (한국은행 ECOS)
  korea_base_rate        한국은행 기준금리 (ECOS)
  korea_stat_search      ECOS 통계 시계열 조회

실행: python server.py   (stdio 전송)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx
from mcp.server.mcpserver import MCPServer

# 일부 프록시 환경은 no_proxy 에 '[::1]' 같은 대괄호 IPv6 표기를 넣는데,
# httpx 는 이걸 포트로 오인해 InvalidURL 을 던진다. 대괄호 항목만 걸러낸다.
for _k in ("no_proxy", "NO_PROXY"):
    if _k in os.environ:
        os.environ[_k] = ",".join(
            p for p in os.environ[_k].split(",") if p and not p.startswith("[")
        )

KST = timezone(timedelta(hours=9))
USER_AGENT = "korea-public-data-mcp/0.1"

CITY_COORDS: dict[str, tuple[float, float]] = {
    "서울": (37.5665, 126.9780),
    "부산": (35.1796, 129.0756),
    "대구": (35.8714, 128.6014),
    "인천": (37.4563, 126.7052),
    "광주": (35.1595, 126.8526),
    "대전": (36.3504, 127.3845),
    "울산": (35.5384, 129.3114),
    "세종": (36.4800, 127.2890),
    "수원": (37.2636, 127.0286),
    "군포": (37.3614, 126.9352),
    "성남": (37.4200, 127.1265),
    "고양": (37.6584, 126.8320),
    "용인": (37.2411, 127.1776),
    "청주": (36.6424, 127.4890),
    "전주": (35.8242, 127.1480),
    "천안": (36.8151, 127.1139),
    "창원": (35.2280, 128.6811),
    "제주": (33.4996, 126.5312),
    "춘천": (37.8813, 127.7298),
    "강릉": (37.7519, 128.8761),
    "포항": (36.0190, 129.3435),
    "목포": (34.8118, 126.3922),
}

WMO_KO: dict[int, str] = {
    0: "맑음", 1: "대체로 맑음", 2: "부분적으로 흐림", 3: "흐림",
    45: "안개", 48: "서리 안개",
    51: "약한 이슬비", 53: "이슬비", 55: "강한 이슬비",
    56: "약한 어는 이슬비", 57: "어는 이슬비",
    61: "약한 비", 63: "비", 65: "강한 비",
    66: "약한 어는 비", 67: "어는 비",
    71: "약한 눈", 73: "눈", 75: "강한 눈", 77: "싸락눈",
    80: "약한 소나기", 81: "소나기", 82: "강한 소나기",
    85: "약한 눈 소나기", 86: "강한 눈 소나기",
    95: "뇌우", 96: "뇌우와 우박", 99: "강한 뇌우와 우박",
}

ECOS_PRESETS: dict[str, tuple[str, str, str]] = {
    "환율_달러": ("731Y001", "D", "0000001"),
    "환율_엔": ("731Y001", "D", "0000002"),
    "환율_유로": ("731Y001", "D", "0000003"),
    "환율_위안": ("731Y001", "D", "0000053"),
    "기준금리": ("722Y001", "D", "0101000"),
    "국고채3년": ("721Y001", "D", "0102000"),
    "소비자물가지수": ("901Y009", "M", "0"),
}

# ECOS 인증키. 비워 두면 공개 테스트키(sample)를 쓰고, 한 번에 10건까지만 받는다.
# ECOS Open API(https://ecos.bok.or.kr/api/)에서 무료 키를 받아 환경변수로 넣으면
# 긴 시계열을 그대로 받을 수 있다.
ECOS_SAMPLE_KEY = os.environ.get("ECOS_API_KEY", "").strip() or "sample"

mcp = MCPServer(
    name="korea-public-data",
    title="한국 공공데이터",
    description="한국 공공 API(날씨·미세먼지·공휴일·한국은행 통계)를 API 키 없이 쓴다.",
    version="0.1.0",
)


# ---------------------------------------------------------------- helpers
def _resolve_city(city: str) -> tuple[float, float, str]:
    name = city.strip()
    if name in CITY_COORDS:
        lat, lon = CITY_COORDS[name]
        return lat, lon, name
    for suffix in ("특별시", "광역시", "특별자치시", "특별자치도", "시", "군", "구"):
        if name.endswith(suffix) and name[: -len(suffix)] in CITY_COORDS:
            base = name[: -len(suffix)]
            lat, lon = CITY_COORDS[base]
            return lat, lon, base
    raise ValueError(
        f"'{city}' 좌표를 모릅니다. 지원 도시: {', '.join(CITY_COORDS)}"
    )


async def _get_json(url: str, params: dict[str, Any] | None = None) -> Any:
    async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": USER_AGENT}) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- tools
@mcp.tool(
    description="한국 도시의 현재 날씨와 오늘·내일 예보(기온·체감·습도·강수확률·풍속). API 키 불필요."
)
async def korea_weather(city: str = "서울") -> str:
    lat, lon, label = _resolve_city(city)
    data = await _get_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                       "precipitation,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_probability_max,sunrise,sunset",
            "timezone": "Asia/Seoul",
            "forecast_days": 2,
        },
    )
    cur = data.get("current", {})
    daily = data.get("daily", {})
    days = []
    for i, d in enumerate(daily.get("time", [])):
        code = daily.get("weather_code", [None] * 9)[i]
        days.append({
            "날짜": d,
            "날씨": WMO_KO.get(code, f"코드 {code}"),
            "최저": daily.get("temperature_2m_min", [None] * 9)[i],
            "최고": daily.get("temperature_2m_max", [None] * 9)[i],
            "강수확률": daily.get("precipitation_probability_max", [None] * 9)[i],
            "일출": daily.get("sunrise", [None] * 9)[i],
            "일몰": daily.get("sunset", [None] * 9)[i],
        })
    code_now = cur.get("weather_code")
    return _dumps({
        "지역": label,
        "현재": {
            "시각": cur.get("time"),
            "기온": cur.get("temperature_2m"),
            "체감": cur.get("apparent_temperature"),
            "습도": cur.get("relative_humidity_2m"),
            "강수량": cur.get("precipitation"),
            "풍속": cur.get("wind_speed_10m"),
            "날씨": WMO_KO.get(code_now, f"코드 {code_now}"),
        },
        "예보": days,
        "출처": "Open-Meteo (CC BY 4.0)",
    })


@mcp.tool(description="한국 도시의 현재 미세먼지(PM10)·초미세먼지(PM2.5) 농도와 등급. API 키 불필요.")
async def korea_air_quality(city: str = "서울") -> str:
    lat, lon, label = _resolve_city(city)
    data = await _get_json(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        {
            "latitude": lat,
            "longitude": lon,
            "current": "pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,ozone",
            "timezone": "Asia/Seoul",
        },
    )
    cur = data.get("current", {})
    pm10, pm25 = cur.get("pm10"), cur.get("pm2_5")

    def grade(v, cuts):
        if v is None:
            return "미확인"
        if v <= cuts[0]:
            return "좋음"
        if v <= cuts[1]:
            return "보통"
        if v <= cuts[2]:
            return "나쁨"
        return "매우나쁨"

    return _dumps({
        "지역": label,
        "시각": cur.get("time"),
        "미세먼지_PM10": {"농도": pm10, "단위": "㎍/㎥", "등급": grade(pm10, (30, 80, 150))},
        "초미세먼지_PM2.5": {"농도": pm25, "단위": "㎍/㎥", "등급": grade(pm25, (15, 35, 75))},
        "등급기준": "환경부 기준",
        "출처": "Open-Meteo Air Quality (CAMS)",
    })


@mcp.tool(
    description="한국 공휴일 목록. 음력(설날·추석·부처님오신날)과 대체공휴일 반영. "
    "date를 넣으면 그 날짜가 공휴일인지만 판정한다. API 키 불필요."
)
def korea_holidays(year: int | None = None, date: str | None = None) -> str:
    import holidays as hol

    if date:
        d = datetime.strptime(str(date), "%Y-%m-%d").date()
        kr = hol.KR(years=d.year)
        name = kr.get(d)
        return _dumps({
            "날짜": str(d),
            "요일": ["월", "화", "수", "목", "금", "토", "일"][d.weekday()],
            "공휴일": bool(name),
            "이름": name or None,
        })

    y = int(year or datetime.now(KST).year)
    kr = hol.KR(years=y)
    items = [
        {"날짜": str(d), "요일": ["월", "화", "수", "목", "금", "토", "일"][d.weekday()], "이름": n}
        for d, n in sorted(kr.items())
    ]
    return _dumps({"연도": y, "공휴일수": len(items), "공휴일": items,
                   "출처": "python-holidays"})


# ECOS 공개 테스트키(sample)는 한 번에 10건까지만 돌려준다. 11건 이상을 요청하면
# ERROR-301 이 오고 데이터가 통째로 비어 버린다. 그래서 sample 키를 쓰는 동안은
# limit 을 10으로 잘라 요청하고, 잘랐다는 사실을 응답에 남긴다.
ECOS_SAMPLE_MAX_ROWS = 10


def _clamp_limit(limit: int) -> tuple[int, bool]:
    if ECOS_SAMPLE_KEY == "sample" and limit > ECOS_SAMPLE_MAX_ROWS:
        return ECOS_SAMPLE_MAX_ROWS, True
    return limit, False


async def _ecos(stat: str, cycle: str, item: str, start: str, end: str, limit: int) -> str:
    # ECOS는 주기마다 날짜 형식이 다르다: D=YYYYMMDD, M=YYYYMM, Q=YYYYQn, A=YYYY
    def fmt(v: str, cyc: str) -> str:
        v = str(v).replace("-", "").strip()
        if cyc == "A":
            return v[:4]
        if cyc == "M":
            return v[:6]
        if cyc == "Q":
            return f"{v[:4]}Q{(int(v[4:6]) - 1) // 3 + 1}" if len(v) >= 6 else v
        return v[:8]

    requested_start, end = fmt(start, cycle), fmt(end, cycle)
    limit, clamped = _clamp_limit(limit)

    async def fetch(idx_from: int, idx_to: int) -> tuple[dict, list, int | None]:
        url = (
            f"https://ecos.bok.or.kr/api/StatisticSearch/{ECOS_SAMPLE_KEY}/json/kr/"
            f"{idx_from}/{idx_to}/{stat}/{cycle}/{requested_start}/{end}/{item}"
        )
        data = await _get_json(url)
        body = data.get("StatisticSearch") or {}
        rows = body.get("row", []) or []
        total = body.get("list_total_count")
        try:
            total = int(total) if total is not None else None
        except (TypeError, ValueError):
            total = None
        return data, rows, total

    # ECOS는 구간의 '앞쪽(오래된 쪽)'부터 돌려주지만, URL의 앞 두 숫자가
    # '시작/끝 순번'이라 최신 구간으로 바로 건너뛸 수 있다. 먼저 전체 건수를
    # 확인하고, 마지막 limit 건만 요청한다.
    data, rows, total = await fetch(1, 1)
    if total and total > 1:
        idx_to = total
        idx_from = max(1, total - limit + 1)
        if (idx_from, idx_to) != (1, 1):
            data2, rows2, total2 = await fetch(idx_from, idx_to)
            if rows2:
                data, rows, total = data2, rows2, total2 or total

    body = data.get("StatisticSearch")
    if not body:
        return _dumps({
            "error": "ECOS 응답에 데이터가 없습니다",
            "ecos_result": data.get("RESULT"),
            "raw": str(data)[:300],
        })
    if len(rows) > limit:
        rows = rows[-limit:]
    out = {
        "통계": rows[0].get("STAT_NAME") if rows else None,
        "항목": rows[0].get("ITEM_NAME1") if rows else None,
        "단위": rows[0].get("UNIT_NAME") if rows else None,
        "주기": cycle,
        "기간": f"{rows[0].get('TIME') if rows else requested_start} ~ {rows[-1].get('TIME') if rows else end}",
        "요청기간": f"{requested_start} ~ {end}",
        "건수": len(rows),
        "전체관측수": total,
        "데이터": [{"시각": r.get("TIME"), "값": r.get("DATA_VALUE")} for r in rows],
        "출처": "한국은행 ECOS",
    }
    if clamped:
        out["안내"] = (
            f"sample 키는 한 번에 {ECOS_SAMPLE_MAX_ROWS}건까지만 준다. "
            "더 긴 시계열이 필요하면 ECOS 인증키를 발급받아 환경변수 ECOS_API_KEY 에 넣으세요."
        )
    return _dumps(out)


@mcp.tool(
    description="한국은행 ECOS 주요 환율(매매기준율)을 본다. 원/달러·원/엔·원/유로·원/위안. API 키 불필요."
)
async def korea_exchange_rate(
    currency: Literal["USD", "JPY", "EUR", "CNY"] = "USD",
    start: str | None = None,
    end: str | None = None,
    limit: int = 30,
) -> str:
    mapping = {
        "USD": ("0000001", "원/미국달러"),
        "JPY": ("0000002", "원/일본엔(100엔)"),
        "EUR": ("0000003", "원/유로"),
        "CNY": ("0000053", "원/중국위안"),
    }
    item, _label = mapping[currency]
    e = end or datetime.now(KST).strftime("%Y%m%d")
    s = start or (datetime.now(KST) - timedelta(days=30)).strftime("%Y%m%d")
    return await _ecos("731Y001", "D", item, s, e, limit)


@mcp.tool(description="한국은행 기준금리를 최근 시계열로 본다. API 키 불필요.")
async def korea_base_rate(
    start: str | None = None, end: str | None = None, limit: int = 30
) -> str:
    e = end or datetime.now(KST).strftime("%Y%m%d")
    s = start or (datetime.now(KST) - timedelta(days=60)).strftime("%Y%m%d")
    return await _ecos("722Y001", "D", "0101000", s, e, limit)


@mcp.tool(
    description="한국은행 ECOS 통계를 이름(preset) 또는 통계코드로 조회한다. API 키 불필요."
)
async def korea_stat_search(
    preset: Literal[
        "환율_달러", "환율_엔", "환율_유로", "환율_위안",
        "기준금리", "국고채3년", "소비자물가지수",
    ] | None = None,
    stat_code: str | None = None,
    cycle: str | None = None,
    item_code: str | None = None,
    start: str | None = None,
    end: str | None = None,
    limit: int = 20,
) -> str:
    e = end or datetime.now(KST).strftime("%Y%m%d")
    s = start or (datetime.now(KST) - timedelta(days=400)).strftime("%Y%m%d")
    if preset:
        stat, cyc, itm = ECOS_PRESETS[preset]
        return await _ecos(stat, cyc, itm, s, e, limit)
    if not (stat_code and cycle and item_code):
        return _dumps({
            "error": "preset 을 쓰거나 stat_code·cycle·item_code 를 모두 넣어야 합니다.",
            "사용가능_preset": list(ECOS_PRESETS),
        })
    return await _ecos(stat_code, cycle, item_code, s, e, limit)


@mcp.tool(
    description="한국은행 ECOS 주요지표 100선 스냅샷. 환율·금리·물가·고용·성장률 등 최신 값을 한 번에 본다. API 키 불필요."
)
async def korea_key_indicators(limit: int = 20) -> str:
    limit, clamped = _clamp_limit(limit)
    url = f"https://ecos.bok.or.kr/api/KeyStatisticList/{ECOS_SAMPLE_KEY}/json/kr/1/{limit}/"
    data = await _get_json(url)
    body = data.get("KeyStatisticList")
    if not body:
        return _dumps({"error": "ECOS 응답에 데이터가 없습니다", "raw": str(data)[:300]})
    rows = body.get("row", [])
    out = {
        "전체지표수": body.get("list_total_count"),
        "반환": len(rows),
        "지표": [
            {
                "분류": r.get("CLASS_NAME"),
                "지표명": r.get("KEYSTAT_NAME"),
                "값": r.get("DATA_VALUE"),
                "단위": r.get("UNIT_NAME"),
                "기준시점": r.get("CYCLE"),
            }
            for r in rows
        ],
        "출처": "한국은행 ECOS 주요지표",
    }
    if clamped:
        out["안내"] = (
            f"sample 키는 한 번에 {ECOS_SAMPLE_MAX_ROWS}건까지만 준다. "
            "더 많이 보려면 ECOS 인증키를 발급받아 ECOS_SAMPLE_KEY 를 바꾸세요."
        )
    return _dumps(out)


@mcp.tool(
    description="한국은행 ECOS 통계표를 코드나 이름으로 찾는다. 통계코드·주기·항목코드를 모를 때 여기서 먼저 찾는다. API 키 불필요."
)
async def korea_stat_catalog(stat_code: str | None = None, limit: int = 20) -> str:
    """stat_code 를 주면 그 통계표의 항목(ITEM_CODE) 목록을, 없으면 통계표 목록을 돌려준다."""
    limit, clamped = _clamp_limit(limit)
    if stat_code:
        url = (
            f"https://ecos.bok.or.kr/api/StatisticItemList/{ECOS_SAMPLE_KEY}/json/kr/"
            f"1/{limit}/{stat_code}"
        )
        data = await _get_json(url)
        body = data.get("StatisticItemList")
        if not body:
            return _dumps({"error": "항목을 찾지 못했습니다", "ecos_result": data.get("RESULT")})
        rows = body.get("row", [])
        out = {
            "통계코드": stat_code,
            "통계명": rows[0].get("STAT_NAME") if rows else None,
            "전체항목수": body.get("list_total_count"),
            "항목": [
                {
                    "항목코드": r.get("ITEM_CODE"),
                    "항목명": r.get("ITEM_NAME"),
                    "주기": r.get("CYCLE"),
                    "단위": r.get("UNIT_NAME"),
                    "시작": r.get("START_TIME"),
                    "끝": r.get("END_TIME"),
                    "데이터수": r.get("DATA_CNT"),
                }
                for r in rows
            ],
            "출처": "한국은행 ECOS",
        }
        if clamped:
            out["안내"] = (
                f"sample 키는 한 번에 {ECOS_SAMPLE_MAX_ROWS}건까지만 준다. "
                "더 많이 보려면 ECOS 인증키를 발급받아 ECOS_SAMPLE_KEY 를 바꾸세요."
            )
        return _dumps(out)

    url = f"https://ecos.bok.or.kr/api/StatisticTableList/{ECOS_SAMPLE_KEY}/json/kr/1/{limit}/"
    data = await _get_json(url)
    body = data.get("StatisticTableList")
    if not body:
        return _dumps({"error": "통계표를 찾지 못했습니다", "raw": str(data)[:300]})
    rows = body.get("row", [])
    out = {
        "전체통계표수": body.get("list_total_count"),
        "반환": len(rows),
        "통계표": [
            {
                "통계코드": r.get("STAT_CODE"),
                "통계명": r.get("STAT_NAME"),
                "주기": r.get("CYCLE"),
                "검색가능": r.get("SRCH_YN"),
                "기관": r.get("ORG_NAME"),
            }
            for r in rows
        ],
        "안내": "stat_code 를 넣으면 그 통계표의 항목코드 목록을 볼 수 있다.",
        "출처": "한국은행 ECOS",
    }
    if clamped:
        out["안내"] += (
            f" sample 키는 한 번에 {ECOS_SAMPLE_MAX_ROWS}건까지만 준다."
        )
    return _dumps(out)


def main() -> None:
    """stdio 전송으로 서버를 띄운다. `korea-public-data-mcp` 콘솔 스크립트 진입점."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
