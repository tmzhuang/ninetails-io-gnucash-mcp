# Production image for a MySQL/MariaDB book served over streamable HTTP
# (src/gnucash_mcp/http.py). Unlike the root Dockerfile (a demo with
# sample books for MCP registries), it holds no book: the URI, the
# token and the allowed hosts come from the environment.
#
#   GNUCASH_BOOK_URI           mysql+pymysql://user:pass@host:3306/db
#   GNUCASH_MCP_TOKEN          bearer token clients send
#   GNUCASH_MCP_ALLOWED_HOSTS  e.g. gnucash-mcp.example.com
#   GNUCASH_MCP_MODULES        optional, e.g. bookkeeper
#
# Audit logs go to /logs; mount it to keep them.

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra mysql --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --extra mysql

RUN mkdir /logs && chown 1000:1000 /logs
USER 1000:1000

ENV GNUCASH_MCP_TRANSPORT=streamable-http \
    GNUCASH_MCP_PORT=8000 \
    GNUCASH_LOG_DIR=/logs \
    PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz', timeout=4)"]

CMD ["gnucash-mcp"]
