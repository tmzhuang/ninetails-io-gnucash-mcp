"""The streamable HTTP entrypoint's token check and health route."""

from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from gnucash_mcp.http import build_app

INIT = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
               "clientInfo": {"name": "test", "version": "0"}},
}
HEADERS = {"Accept": "application/json, text/event-stream", "Host": "mcp.test"}


def _client():
    mcp = FastMCP("test")

    @mcp.tool()
    def ping() -> str:
        return "pong"

    return TestClient(build_app(mcp, "s3cret", ["mcp.test"]), base_url="http://mcp.test")


def test_health_needs_no_token():
    with _client() as c:
        assert c.get("/healthz").json() == {"ok": True}


def test_missing_or_wrong_token_is_401():
    with _client() as c:
        assert c.post("/mcp", json=INIT, headers=HEADERS).status_code == 401
        bad = {**HEADERS, "Authorization": "Bearer nope"}
        assert c.post("/mcp", json=INIT, headers=bad).status_code == 401


def test_right_token_initializes():
    with _client() as c:
        ok = {**HEADERS, "Authorization": "Bearer s3cret"}
        r = c.post("/mcp", json=INIT, headers=ok)
        assert r.status_code == 200
        assert "serverInfo" in r.text


def test_unknown_host_is_refused():
    with _client() as c:
        h = {**HEADERS, "Host": "evil.example", "Authorization": "Bearer s3cret"}
        assert c.post("/mcp", json=INIT, headers=h).status_code in (400, 421)
