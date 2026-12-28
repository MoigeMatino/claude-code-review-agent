# The public demo of second look (#50, build log 19): the review page with a scripted Claude.
#
# No API key is set anywhere, and the server reviews only the sample codebase, so the hosted
# page can't spend money or read anything else. Only what the demo reads is copied: the code,
# the sample codebase and the benchmark reports. Not the answer key, not the other codebases.

FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.9.27 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first, in their own layer, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY README.md ./
COPY review_agent ./review_agent
COPY bench/codebases/invoicing ./bench/codebases/invoicing
COPY reports ./reports
RUN uv sync --frozen --no-dev && chmod -R a+rX /app


FROM python:3.14-slim
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=10000
WORKDIR /app
RUN useradd --create-home --uid 10001 app
COPY --from=builder /app /app

# Read-only for the service; the made-up history goes in a temporary folder.
USER app
EXPOSE 10000
CMD ["review-agent-serve", "--public"]
