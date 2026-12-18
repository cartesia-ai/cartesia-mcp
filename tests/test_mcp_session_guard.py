"""Tests for hosted MCP session cap middleware."""

import hashlib
import json
import logging
import time

from mcp.server.streamable_http import MCP_SESSION_ID_HEADER
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.hosted import health
from cartesia_mcp.mcp_http import opens_legacy_mcp_session
from cartesia_mcp.mcp_session_guard import (
    MCP_MAX_CONCURRENT_SESSIONS,
    MCP_SESSION_IDLE_TIMEOUT_SECONDS,
    McpSessionCapMiddleware,
    bound_session_count,
    configure_hosted_session_manager,
    report_tool_call,
)


class _FakeServer:
    pass


class _FakeTransport:
    def __init__(self) -> None:
        self.terminated = False

    async def terminate(self) -> None:
        self.terminated = True


def _token_bucket(token: str) -> str:
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
    return f"tok:{digest}"


def _client(session_manager: StreamableHTTPSessionManager) -> TestClient:
    created = 0

    async def _ok_mcp(request: Request) -> JSONResponse:
        nonlocal created
        if request.headers.get(MCP_SESSION_ID_HEADER) is not None:
            return JSONResponse({"ok": True})
        if not opens_legacy_mcp_session(request):
            return JSONResponse({"ok": True})
        created += 1
        new_id = f"created-{created}"
        session_manager._server_instances[new_id] = _FakeTransport()
        return JSONResponse({"ok": True}, headers={MCP_SESSION_ID_HEADER: new_id})

    app = Starlette(routes=[Route("/mcp", endpoint=_ok_mcp, methods=["GET", "POST"])])
    app.add_middleware(
        McpSessionCapMiddleware,
        session_manager=session_manager,
    )
    return TestClient(app)


def _session_manager(
    *,
    active: int,
    buckets: dict[str, str] | None = None,
    last_seen: dict[str, float] | None = None,
) -> StreamableHTTPSessionManager:
    now = time.monotonic()
    manager = StreamableHTTPSessionManager(_FakeServer())
    manager._server_instances = {f"s{i}": _FakeTransport() for i in range(active)}
    manager._session_owners = {f"s{i}": object() for i in range(active)}
    manager._session_buckets = (
        buckets
        if buckets is not None
        else {f"s{i}": f"tok:other-{i}" for i in range(active)}
    )
    manager._session_last_seen = (
        last_seen if last_seen is not None else {f"s{i}": now for i in range(active)}
    )
    return manager


def _eviction_payloads(caplog) -> list[dict]:
    payloads = []
    for rec in caplog.records:
        message = rec.getMessage()
        if "mcp_session_evicted" not in message:
            continue
        payloads.append(json.loads(message))
    return payloads


def test_configure_hosted_session_manager_sets_idle_timeout():
    manager = _session_manager(active=0)
    configure_hosted_session_manager(manager)
    assert manager.session_idle_timeout == MCP_SESSION_IDLE_TIMEOUT_SECONDS
    assert MCP_SESSION_IDLE_TIMEOUT_SECONDS == 30 * 60
    assert bound_session_count() == 0


def test_session_cap_allows_new_session_under_limit():
    manager = _session_manager(active=MCP_MAX_CONCURRENT_SESSIONS - 1)
    response = _client(manager).post(
        "/mcp", json={"jsonrpc": "2.0", "method": "initialize"}
    )
    assert response.status_code == 200
    assert not next(iter(manager._server_instances.values())).terminated


def test_same_bucket_initialize_below_cap_replaces_and_does_not_grow(caplog):
    caller = "caller-token"
    manager = _session_manager(
        active=1,
        buckets={"s0": _token_bucket(caller)},
    )
    prior = manager._server_instances["s0"]
    with caplog.at_level(logging.WARNING, logger="cartesia_mcp.mcp"):
        response = _client(manager).post(
            "/mcp",
            headers={"authorization": f"Bearer {caller}"},
            json={"jsonrpc": "2.0", "method": "initialize"},
        )
    assert response.status_code == 200
    assert prior.terminated
    assert "s0" not in manager._server_instances
    assert len(manager._server_instances) == 1
    created = response.headers[MCP_SESSION_ID_HEADER]
    assert manager._session_buckets[created] == _token_bucket(caller)
    payloads = _eviction_payloads(caplog)
    assert len(payloads) == 1
    assert payloads[0]["reason"] == "replace"


def test_different_buckets_coexist_below_cap():
    manager = _session_manager(active=0)
    client = _client(manager)
    first = client.post(
        "/mcp",
        headers={"authorization": "Bearer tok-a"},
        json={"jsonrpc": "2.0", "method": "initialize"},
    )
    second = client.post(
        "/mcp",
        headers={"authorization": "Bearer tok-b"},
        json={"jsonrpc": "2.0", "method": "initialize"},
    )
    assert first.status_code == 200
    assert second.status_code == 200
    first_id = first.headers[MCP_SESSION_ID_HEADER]
    second_id = second.headers[MCP_SESSION_ID_HEADER]
    assert first_id != second_id
    assert len(manager._server_instances) == 2
    assert manager._session_buckets[first_id] == _token_bucket("tok-a")
    assert manager._session_buckets[second_id] == _token_bucket("tok-b")
    assert not any(
        transport.terminated for transport in manager._server_instances.values()
    )


def test_session_cap_same_bucket_replaces_owner_not_fifo(caplog):
    caller = "caller-token"
    buckets = {f"s{i}": f"tok:other-{i}" for i in range(MCP_MAX_CONCURRENT_SESSIONS)}
    buckets["s1"] = _token_bucket(caller)
    manager = _session_manager(
        active=MCP_MAX_CONCURRENT_SESSIONS,
        buckets=buckets,
    )
    fifo = manager._server_instances["s0"]
    owned = manager._server_instances["s1"]
    with caplog.at_level(logging.WARNING, logger="cartesia_mcp.mcp"):
        response = _client(manager).post(
            "/mcp",
            headers={"authorization": f"Bearer {caller}"},
            json={"jsonrpc": "2.0", "method": "initialize"},
        )
    assert response.status_code == 200
    assert not fifo.terminated
    assert "s0" in manager._server_instances
    assert owned.terminated
    assert "s1" not in manager._server_instances
    assert "s1" not in manager._session_buckets
    assert "s1" not in manager._session_owners
    assert "s1" not in manager._session_last_seen
    payloads = _eviction_payloads(caplog)
    assert len(payloads) == 1
    assert payloads[0]["evicted"] == "s1"
    assert payloads[0]["reason"] == "replace"


def test_session_cap_evicts_idle_before_recently_used(caplog):
    now = time.monotonic()
    last_seen = {f"s{i}": now for i in range(MCP_MAX_CONCURRENT_SESSIONS)}
    last_seen["s1"] = now - MCP_SESSION_IDLE_TIMEOUT_SECONDS - 1
    manager = _session_manager(
        active=MCP_MAX_CONCURRENT_SESSIONS,
        last_seen=last_seen,
    )
    hot = manager._server_instances["s0"]
    idle = manager._server_instances["s1"]
    with caplog.at_level(logging.WARNING, logger="cartesia_mcp.mcp"):
        response = _client(manager).post(
            "/mcp", json={"jsonrpc": "2.0", "method": "initialize"}
        )
    assert response.status_code == 200
    assert not hot.terminated
    assert "s0" in manager._server_instances
    assert idle.terminated
    assert "s1" not in manager._server_instances
    assert "s1" not in manager._session_buckets
    assert "s1" not in manager._session_owners
    payloads = _eviction_payloads(caplog)
    assert len(payloads) == 1
    assert payloads[0]["evicted"] == "s1"
    assert payloads[0]["reason"] == "idle"


def test_session_cap_all_hot_returns_503_and_terminates_nobody():
    manager = _session_manager(active=MCP_MAX_CONCURRENT_SESSIONS)
    client = _client(manager)
    post = client.post("/mcp", json={"jsonrpc": "2.0", "method": "initialize"})
    get = client.get("/mcp")
    assert post.status_code == 503
    assert get.status_code == 503
    assert post.headers["retry-after"] == "30"
    assert get.headers["retry-after"] == "30"
    assert post.json()["error"] == "service_unavailable"
    assert len(manager._server_instances) == MCP_MAX_CONCURRENT_SESSIONS
    assert not any(
        transport.terminated for transport in manager._server_instances.values()
    )


def test_modern_request_does_not_open_or_replace_a_session():
    caller = "caller-token"
    manager = _session_manager(
        active=1,
        buckets={"s0": _token_bucket(caller)},
    )
    prior = manager._server_instances["s0"]
    response = _client(manager).post(
        "/mcp",
        headers={
            "authorization": f"Bearer {caller}",
            "mcp-protocol-version": "2026-07-28",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call"},
    )
    assert response.status_code == 200
    assert MCP_SESSION_ID_HEADER not in response.headers
    assert not prior.terminated
    assert "s0" in manager._server_instances
    assert len(manager._server_instances) == 1


def test_modern_request_at_cap_is_not_rejected():
    manager = _session_manager(active=MCP_MAX_CONCURRENT_SESSIONS)
    response = _client(manager).post(
        "/mcp",
        headers={"mcp-protocol-version": "2026-07-28"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/call"},
    )
    assert response.status_code == 200
    assert len(manager._server_instances) == MCP_MAX_CONCURRENT_SESSIONS
    assert not any(
        transport.terminated for transport in manager._server_instances.values()
    )


def test_handshake_protocol_version_still_counts_as_new_session():
    manager = _session_manager(active=MCP_MAX_CONCURRENT_SESSIONS)
    response = _client(manager).post(
        "/mcp",
        headers={"mcp-protocol-version": "2025-11-25"},
        json={"jsonrpc": "2.0", "method": "initialize"},
    )
    assert response.status_code == 503
    assert len(manager._server_instances) == MCP_MAX_CONCURRENT_SESSIONS


def test_session_cap_existing_session_at_cap_refreshes_last_seen():
    now = time.monotonic()
    last_seen = {f"s{i}": now - 10 for i in range(MCP_MAX_CONCURRENT_SESSIONS)}
    manager = _session_manager(
        active=MCP_MAX_CONCURRENT_SESSIONS,
        last_seen=last_seen,
    )
    before = manager._session_last_seen["s0"]
    response = _client(manager).post(
        "/mcp",
        headers={MCP_SESSION_ID_HEADER: "s0"},
        json={"jsonrpc": "2.0", "method": "tools/list"},
    )
    assert response.status_code == 200
    assert manager._session_last_seen["s0"] > before
    assert len(manager._server_instances) == MCP_MAX_CONCURRENT_SESSIONS
    assert not any(
        transport.terminated for transport in manager._server_instances.values()
    )


def test_session_buckets_written_on_create_and_cleaned_on_evict(caplog):
    caller = "create-token"
    manager = _session_manager(active=0)
    sdk_owner = object()
    manager._session_owners = {"created-1": sdk_owner}
    create = _client(manager).post(
        "/mcp",
        headers={"authorization": f"Bearer {caller}"},
        json={"jsonrpc": "2.0", "method": "initialize"},
    )
    assert create.status_code == 200
    created = create.headers[MCP_SESSION_ID_HEADER]
    assert manager._session_owners[created] is sdk_owner
    assert manager._session_buckets[created] == _token_bucket(caller)
    assert created in manager._session_last_seen

    now = time.monotonic()
    manager._server_instances = {
        f"s{i}": _FakeTransport() for i in range(MCP_MAX_CONCURRENT_SESSIONS)
    }
    manager._session_owners = {
        f"s{i}": object() for i in range(MCP_MAX_CONCURRENT_SESSIONS)
    }
    manager._session_buckets = {
        f"s{i}": f"tok:other-{i}" for i in range(MCP_MAX_CONCURRENT_SESSIONS)
    }
    manager._session_buckets["s3"] = _token_bucket(caller)
    manager._session_last_seen = {
        f"s{i}": now for i in range(MCP_MAX_CONCURRENT_SESSIONS)
    }
    with caplog.at_level(logging.WARNING, logger="cartesia_mcp.mcp"):
        replace = _client(manager).post(
            "/mcp",
            headers={"authorization": f"Bearer {caller}"},
            json={"jsonrpc": "2.0", "method": "initialize"},
        )
    assert replace.status_code == 200
    replaced = replace.headers[MCP_SESSION_ID_HEADER]
    assert "s3" not in manager._session_buckets
    assert "s3" not in manager._session_owners
    assert "s3" not in manager._session_last_seen
    assert manager._session_buckets[replaced] == _token_bucket(caller)
    assert _eviction_payloads(caplog)[0]["reason"] == "replace"


def test_health_includes_session_count():
    manager = _session_manager(active=3)
    configure_hosted_session_manager(manager)
    app = Starlette(routes=[Route("/health", endpoint=health, methods=["GET"])])
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "sessions": 3,
        "session_cap": MCP_MAX_CONCURRENT_SESSIONS,
    }


def test_report_tool_call_emits_count_and_duration(monkeypatch):
    sent: list[bytes] = []

    class _Sock:
        def setblocking(self, _flag: bool) -> None:
            return None

        def sendto(self, payload: bytes, _addr: tuple[str, int]) -> None:
            sent.append(payload)

        def close(self) -> None:
            return None

    monkeypatch.setenv("DD_DOGSTATSD_URL", "udp://127.0.0.1:8125")
    monkeypatch.setenv("DD_ENV", "test")
    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.socket.socket",
        lambda *_args, **_kwargs: _Sock(),
    )
    report_tool_call("text_to_speech", "ok", 12.345, mcp_client="cursor-vscode")
    report_tool_call("bad tool", "nope", 1.0)
    count, duration, bad_count, bad_duration = (p.decode() for p in sent)
    assert count.startswith("mcp.tool.calls:1|c|")
    assert duration.startswith("mcp.tool.duration:12.3|d|")
    for payload in (count, duration):
        assert "tool:text_to_speech" in payload
        assert "outcome:ok" in payload
        assert "mcp_client:cursor-vscode" in payload
        assert "env:test" in payload
    for payload in (bad_count, bad_duration):
        assert "tool:other" in payload
        assert "outcome:unknown" in payload
        assert "mcp_client:other" in payload


def test_report_output_directory_metrics_emits_dogstatsd(monkeypatch):
    from cartesia_mcp.mcp_session_guard import report_output_directory_metrics

    sent: list[bytes] = []

    class _Sock:
        def setblocking(self, _flag: bool) -> None:
            return None

        def sendto(self, payload: bytes, _addr: tuple[str, int]) -> None:
            sent.append(payload)

        def close(self) -> None:
            return None

    monkeypatch.setenv("DD_DOGSTATSD_URL", "udp://127.0.0.1:8125")
    monkeypatch.setenv("DD_ENV", "test")
    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.socket.socket",
        lambda *_args, **_kwargs: _Sock(),
    )
    report_output_directory_metrics(files=3, total_bytes=4096, purged=2)
    assert len(sent) == 3
    assert b"mcp.output.files:3|g|" in sent[0]
    assert b"mcp.output.bytes:4096|g|" in sent[1]
    assert b"mcp.output.purged:2|c|" in sent[2]
    assert b"service:mcp-cartesia-ai" in sent[0]


def test_same_bucket_replace_does_not_count_as_evicted_metric(monkeypatch):
    evicted_values: list[int] = []

    def _capture(_active: int, *, evicted: int = 0) -> None:
        evicted_values.append(evicted)

    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.report_session_metrics",
        _capture,
    )
    caller = "caller-token"
    manager = _session_manager(
        active=1,
        buckets={"s0": _token_bucket(caller)},
    )
    response = _client(manager).post(
        "/mcp",
        headers={"authorization": f"Bearer {caller}"},
        json={"jsonrpc": "2.0", "method": "initialize"},
    )
    assert response.status_code == 200
    assert evicted_values[-1] == 0


def test_idle_eviction_counts_as_evicted_metric(monkeypatch):
    evicted_values: list[int] = []

    def _capture(_active: int, *, evicted: int = 0) -> None:
        evicted_values.append(evicted)

    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.report_session_metrics",
        _capture,
    )
    now = time.monotonic()
    last_seen = {f"s{i}": now for i in range(MCP_MAX_CONCURRENT_SESSIONS)}
    last_seen["s1"] = now - MCP_SESSION_IDLE_TIMEOUT_SECONDS - 1
    manager = _session_manager(
        active=MCP_MAX_CONCURRENT_SESSIONS,
        last_seen=last_seen,
    )
    response = _client(manager).post(
        "/mcp", json={"jsonrpc": "2.0", "method": "initialize"}
    )
    assert response.status_code == 200
    assert evicted_values[-1] == 1
