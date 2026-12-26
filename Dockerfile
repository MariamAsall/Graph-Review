FROM python:3.12-slim
ENV UV_NO_CACHE=1 UV_LINK_MODE=copy UV_HTTP_TIMEOUT=300
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

RUN useradd -m -u 1000 user
USER user
WORKDIR /home/user/app

COPY --chown=user pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=user src ./src
COPY --chown=user shop ./shop
COPY --chown=user benchmark ./benchmark
RUN uv sync --frozen --no-dev

ENV QDRANT_URL=qdrant_local PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uv run --no-sync graphreview index && uv run --no-sync uvicorn graph_review.api:app --host 0.0.0.0 --port $PORT"]