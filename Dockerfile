FROM python:3.11-slim

# 設定環境變數
# PYTHONUNBUFFERED=1: 讓 Log 即時輸出
# UV_PROJECT_ENVIRONMENT: 指定 venv 安裝位置 (避開 /app，避免被 Volume 覆蓋)
# UV_COMPILE_BYTECODE=1: 安裝時自動編譯 .pyc，加快啟動
ENV PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT="/opt/venv" \
    UV_COMPILE_BYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock README.md ./

RUN uv sync --frozen --no-install-project --extra jetson

COPY . .

RUN uv sync --frozen --extra jetson

EXPOSE 8000

CMD ["uv", "run", "prod"]