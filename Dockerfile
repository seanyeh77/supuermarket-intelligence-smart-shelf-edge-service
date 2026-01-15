FROM nvcr.io/nvidia/l4t-base:r32.4.3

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