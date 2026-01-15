FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md ./

RUN uv sync

RUN uv pip install --no-cache-dir ".[jetson]"


# 複製程式碼
COPY . .

# 開放 8000 port
EXPOSE 8000

# 執行應用程式
CMD ["uv", "run", "prod"]