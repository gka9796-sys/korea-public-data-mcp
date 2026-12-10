# korea-public-data-mcp

한국 공공데이터를 Claude·ChatGPT·Cursor 같은 AI에서 바로 쓰게 해 주는 **MCP(Model Context Protocol) 서버**입니다.
**API 키가 필요 없습니다.** 설치하고 설정 파일에 한 줄 넣으면 끝납니다.

## 되는 것 (8개 도구)

| 도구 | 하는 일 | 데이터 출처 |
|---|---|---|
| `korea_weather` | 현재 날씨 + 오늘·내일 예보 (기온·체감·습도·강수확률·풍속·일출·일몰) | Open-Meteo |
| `korea_air_quality` | 미세먼지(PM10)·초미세먼지(PM2.5) 농도와 등급 | Open-Meteo Air Quality (CAMS) |
| `korea_holidays` | 공휴일 목록·특정 날짜 판정. 음력(설날·추석·부처님오신날)과 대체공휴일 반영 | python-holidays |
| `korea_exchange_rate` | 원/달러·원/엔·원/유로·원/위안 매매기준율 시계열 | 한국은행 ECOS |
| `korea_base_rate` | 한국은행 기준금리 시계열 | 한국은행 ECOS |
| `korea_stat_search` | ECOS 통계를 이름 또는 통계코드로 조회 (소비자물가·국고채 등) | 한국은행 ECOS |
| `korea_key_indicators` | **한국은행 주요지표 100선** 스냅샷. 환율·금리·물가·고용·성장률 최신값을 한 번에 | 한국은행 ECOS |
| `korea_stat_catalog` | ECOS 통계표·항목코드 찾기. 코드를 모를 때 여기서 먼저 검색 | 한국은행 ECOS |

## 왜 이 조합인가

한국 공공 API 상당수는 `data.go.kr` 인증키가 필요합니다. 기상청 단기예보, 천문연 공휴일, 법제처 법령 API 모두 키가 없으면 `SERVICE_KEY_IS_NULL` 이 돌아옵니다.
그래서 **키 없이 실제로 호출되는 것만** 골랐습니다. 전부 직접 호출해 응답을 확인했습니다.

## 설치

```bash
git clone https://github.com/gka9796-sys/korea-public-data-mcp.git
cd korea-public-data-mcp
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## AI에 연결하기

### Claude Desktop
`~/Library/Application Support/Claude/claude_desktop_config.json` (macOS)
`%APPDATA%\Claude\claude_desktop_config.json` (Windows)

```json
{
  "mcpServers": {
    "korea-public-data": {
      "command": "/절대경로/korea-public-data-mcp/.venv/bin/python",
      "args": ["/절대경로/korea-public-data-mcp/server.py"]
    }
  }
}
```

### Claude Code
```bash
claude mcp add korea-public-data -- /절대경로/.venv/bin/python /절대경로/server.py
```

### Cursor
`~/.cursor/mcp.json` 에 같은 형식으로 넣습니다.

## 직접 실행해 보기

```bash
# 도구 함수 단위 테스트 (네트워크 호출 포함)
.venv/bin/python test_tools.py

# MCP 프로토콜 레벨 통합 테스트 (서버를 실제로 띄우고 클라이언트로 붙음)
.venv/bin/python test_protocol.py
```

## 응답 예시

`korea_weather(city="군포")`

```json
{
  "지역": "군포",
  "현재": {
    "시각": "2026-12-10T23:00",
    "기온": 3.1,
    "체감": 0.3,
    "습도": 94,
    "풍속": 7.6,
    "날씨": "부분적으로 흐림"
  },
  "예보": [
    {"날짜": "2026-12-11", "날씨": "부분적으로 흐림", "최저": -1.1, "최고": 6.5, "강수확률": 49}
  ]
}
```

## 지원 도시

서울·부산·대구·인천·광주·대전·울산·세종·수원·군포·성남·고양·용인·청주·전주·천안·창원·제주·춘천·강릉·포항·목포

목록에 없으면 위도·경도를 직접 넘기면 됩니다. (`lat`, `lon`)

## 알려진 제약

- **ECOS 는 샘플키(`sample`)를 씁니다.** 한국은행이 공개 테스트용으로 여는 키라 호출량 제한이 있을 수 있습니다. 실사용량이 많아지면 [ECOS 인증키](https://ecos.bok.or.kr/)를 발급받아 `server.py` 의 `ECOS_SAMPLE_KEY` 를 바꾸세요.
- 기상청 단기예보(동네 단위 정밀 예보)는 공공데이터포털 키가 필요해 넣지 않았습니다. 지금은 Open-Meteo 격자 예보입니다.
- 법제처 국가법령 API는 **서버 IP 등록**이 필요해서 넣지 않았습니다.
- 공휴일은 라이브러리 데이터라 임시공휴일·선거일 지정이 늦게 반영될 수 있습니다.


## CLI 로 바로 쓰기 (MCP 클라이언트 없이)

```bash
.venv/bin/python kp.py weather 군포
.venv/bin/python kp.py air 군포
.venv/bin/python kp.py holiday 2026-12-25
.venv/bin/python kp.py holiday --year 2027
.venv/bin/python kp.py fx USD --limit 7
.venv/bin/python kp.py rate --limit 5
.venv/bin/python kp.py stat 소비자물가지수 --limit 6
.venv/bin/python kp.py key --limit 20          # 주요지표 100선
.venv/bin/python kp.py catalog --stat-code 731Y001   # 통계 항목코드 찾기
```

## 라이선스

MIT © 2026 함종식
