# Glama / 컨테이너 실행용 — stdio MCP 서버를 그대로 띄운다.
# Glama 는 이 컨테이너를 띄워 initialize + tools/list 로 서버를 검사한다.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt README.md LICENSE pyproject.toml ./
COPY korea_public_data_mcp ./korea_public_data_mcp
RUN pip install --no-cache-dir -r requirements.txt

# Glama·MCP 클라이언트가 컨테이너를 직접 구동하므로 stdio 로 실행한다.
CMD ["python", "-m", "korea_public_data_mcp.server"]
