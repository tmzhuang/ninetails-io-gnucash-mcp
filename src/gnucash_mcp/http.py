"""Streamable HTTP entrypoint behind a static bearer token.

Selected by ``GNUCASH_MCP_TRANSPORT=streamable-http``. Every path but
``/healthz`` needs ``Authorization: Bearer <GNUCASH_MCP_TOKEN>``. Meant
to run behind a reverse proxy on a private network: the token keeps
other hosts on that network out, the proxy keeps the internet out.

Settings (environment):
    GNUCASH_MCP_TOKEN          required, the bearer token
    GNUCASH_MCP_HOST           bind address, default 0.0.0.0
    GNUCASH_MCP_PORT           default 8000
    GNUCASH_MCP_ALLOWED_HOSTS  comma-separated Host header values the
                               server answers (DNS rebinding protection)
"""

import hmac
import os

import uvicorn
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

OPEN_PATHS = frozenset({"/healthz"})


class BearerToken:
    """ASGI middleware: 401 unless the request carries the token."""

    def __init__(self, app, token: str, open_paths=OPEN_PATHS):
        if not token:
            raise ValueError("GNUCASH_MCP_TOKEN is empty")
        self.app = app
        self.expected = f"Bearer {token}".encode()
        self.open_paths = open_paths

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"] not in self.open_paths:
            given = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(given, self.expected):
                response = JSONResponse(
                    {"error": "unauthorized"}, status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def build_app(mcp, token: str, allowed_hosts: list[str]):
    """The FastMCP server's streamable HTTP app, wrapped in the token check."""
    mcp.settings.stateless_http = True
    mcp.settings.transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=[],
    )

    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(request):
        return JSONResponse({"ok": True})

    return BearerToken(mcp.streamable_http_app(), token)


def serve(mcp) -> None:
    token = os.environ.get("GNUCASH_MCP_TOKEN", "")
    hosts = [h.strip() for h in os.environ.get("GNUCASH_MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]
    if not token or not hosts:
        raise SystemExit("streamable-http needs GNUCASH_MCP_TOKEN and GNUCASH_MCP_ALLOWED_HOSTS")
    app = build_app(mcp, token, hosts)
    uvicorn.run(
        app,
        host=os.environ.get("GNUCASH_MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("GNUCASH_MCP_PORT", "8000")),
        proxy_headers=True,
    )
