"""Tests for hosted /mcp request logging."""

import json
import logging
import socket
import time

from mcp.server.auth.provider import AuthorizationParams
from mcp.shared.auth import OAuthClientInformationFull
from mcp.shared.inbound import MCP_PROTOCOL_VERSION_HEADER
from pydantic import AnyUrl
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.mcp_http import (
    jsonrpc_client_info_from_body,
    jsonrpc_method_from_body,
    jsonrpc_tool_name_from_body,
    redirect_fingerprint,
)
from cartesia_mcp.mcp_request_log import McpRequestLogMiddleware, tool_call_outcome
from cartesia_mcp.oauth_provider import CartesiaOAuthProvider
from cartesia_mcp.oauth_store import MemoryBackend, oauth_store


def _mcp_request_payloads(caplog) -> list[dict]:
    payloads: list[dict] = []
    for record in caplog.records:
        message = record.getMessage()
        if not message.startswith("{"):
            continue
        payload = json.loads(message)
        if payload.get("event") == "mcp_request":
            payloads.append(payload)
    return payloads


def _reset_store() -> None:
    oauth_store.use_backend(MemoryBackend())
    oauth_store.clear()


async def _ok_mcp(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


def _client_app() -> TestClient:
    app = Starlette(
        routes=[
            Route("/mcp", endpoint=_ok_mcp, methods=["GET", "POST"]),
            Route("/health", endpoint=_ok_mcp, methods=["GET"]),
        ]
    )
    app.add_middleware(McpRequestLogMiddleware)
    return TestClient(app)


def _mint_oauth_token() -> str:
    client = OAuthClientInformationFull(
        client_id="log-client",
        client_secret=None,
        redirect_uris=[AnyUrl("cursor://callback")],
        client_name="Cursor",
        token_endpoint_auth_method="none",
    )
    oauth_store.register_client(client)
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        AuthorizationParams(
            state="s",
            scopes=["mcp"],
            code_challenge="challenge",
            redirect_uri=AnyUrl("cursor://callback"),
            redirect_uri_provided_explicitly=True,
            resource=None,
        ),
    )
    oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_logged",
        completing_user_id="user_logged",
    )
    pending = oauth_store.pop_pending(session_id)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    redirect = provider.build_resume_redirect(session_id, pending)
    auth_code = oauth_store.load_authorization_code(
        client,
        redirect.split("code=")[1].split("&")[0],
    )
    assert auth_code is not None
    token = oauth_store.exchange_authorization_code(client, auth_code)
    return token.access_token


def test_jsonrpc_method_from_body_reads_initialize():
    assert (
        jsonrpc_method_from_body(b'{"jsonrpc":"2.0","method":"initialize","id":1}')
        == "initialize"
    )
    assert jsonrpc_method_from_body(b'[{"method":"tools/list"}]') == "tools/list"
    assert jsonrpc_method_from_body(b"not-json") is None
    assert jsonrpc_method_from_body(b'{"params":{}}') is None


def test_jsonrpc_tool_name_from_body_reads_tools_call():
    body = b'{"jsonrpc":"2.0","method":"tools/call","params":{"name":"text_to_speech"}}'
    assert jsonrpc_tool_name_from_body(body) == "text_to_speech"
    assert jsonrpc_tool_name_from_body(b'{"method":"tools/list"}') is None
    weird = b'{"method":"tools/call","params":{"name":"text to speech"}}'
    assert jsonrpc_tool_name_from_body(weird) is None


def test_jsonrpc_client_info_from_body_reads_initialize():
    body = (
        b'{"jsonrpc":"2.0","method":"initialize","id":1,'
        b'"params":{"clientInfo":{"name":"cursor-vscode","version":"1.2.3"}}}'
    )
    info = jsonrpc_client_info_from_body(body)
    assert info is not None
    assert info.name == "cursor-vscode"
    assert info.version == "1.2.3"
    assert jsonrpc_client_info_from_body(b'{"method":"tools/list"}') is None
    missing_name = (
        b'{"method":"initialize","params":{"clientInfo":{"version":"1.0.0"}}}'
    )
    assert jsonrpc_client_info_from_body(missing_name) is None


def test_jsonrpc_client_info_from_body_reads_stateless_meta():
    body = (
        b'{"jsonrpc":"2.0","method":"tools/call","id":1,"params":{"name":"list_voices",'
        b'"_meta":{"io.modelcontextprotocol/clientInfo":{"name":"codex","version":"0.9"}}}}'
    )
    info = jsonrpc_client_info_from_body(body)
    assert info is not None
    assert info.name == "codex"
    assert info.version == "0.9"


def test_redirect_fingerprint_keeps_scheme_and_host():
    assert redirect_fingerprint("https://claude.ai/api/mcp/auth_callback") == (
        "https://claude.ai"
    )
    assert redirect_fingerprint("cursor://anysphere.cursor-mcp/oauth/callback") == (
        "cursor://anysphere.cursor-mcp"
    )
    assert redirect_fingerprint("http://127.0.0.1:8742/callback") == (
        "http://127.0.0.1:8742"
    )
    assert redirect_fingerprint("") is None


def test_tool_call_outcome_classifies_json_results():
    ok = b'{"jsonrpc":"2.0","result":{"content":[]}}'
    assert tool_call_outcome(200, ok) == "ok"
    tool_error = b'{"jsonrpc":"2.0","result":{"isError":true,"content":[]}}'
    assert tool_call_outcome(200, tool_error) == "tool_error"
    rpc_error = b'{"jsonrpc":"2.0","error":{"code":-32602,"message":"bad"}}'
    assert tool_call_outcome(200, rpc_error) == "rpc_error"
    assert tool_call_outcome(429, ok) == "http_error"
    assert tool_call_outcome(200, None) == "unknown"


def test_mcp_request_log_includes_owner_and_rpc(caplog):
    _reset_store()
    access = _mint_oauth_token()
    client = _client_app()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = client.post(
            "/mcp",
            headers={"authorization": f"Bearer {access}"},
            json={"jsonrpc": "2.0", "method": "tools/list", "id": 1},
        )
    assert response.status_code == 200
    payloads = _mcp_request_payloads(caplog)
    assert payloads
    payload = payloads[-1]
    assert payload["rpc"] == "tools/list"
    assert payload["owner_id"] == "org_logged"
    assert payload["user_id"] == "user_logged"
    assert payload["client_name"] == "Cursor"
    assert payload["oauth_redirect"] == "cursor://callback"
    assert payload["mcp_client"] is None
    assert payload["auth"] == "oauth"
    assert payload["status"] == 200
    assert isinstance(payload["sessions"], int)
    message = json.dumps(payload)
    assert access not in message
    assert "sk_car_oauth_test_key" not in message


def test_mcp_request_log_records_initialize_client_info(caplog):
    _reset_store()
    client = _client_app()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = client.post(
            "/mcp",
            headers={
                "user-agent": "Claude-Code/2.0",
                MCP_PROTOCOL_VERSION_HEADER: "2025-03-26",
            },
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "id": 1,
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "claude-code", "version": "2.0.0"},
                },
            },
        )
    assert response.status_code == 200
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["rpc"] == "initialize"
    assert payload["mcp_client"] == "claude-code"
    assert payload["mcp_client_version"] == "2.0.0"
    assert payload["user_agent"] == "Claude-Code/2.0"
    assert payload["protocol_version"] == "2025-03-26"


def test_mcp_request_log_binds_oauth_client_across_calls(caplog):
    """OAuth attribution is keyed by DCR client_id, not the rotating access token."""
    _reset_store()
    access = _mint_oauth_token()
    client = _client_app()
    headers = {"authorization": f"Bearer {access}"}
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "method": "initialize",
                "id": 1,
                "params": {"clientInfo": {"name": "cursor-vscode", "version": "1.2.3"}},
            },
        )
        client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "id": 2,
                "params": {"name": "list_voices"},
            },
        )
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["mcp_client"] == "cursor-vscode"
    assert oauth_store.get_host_client("oauth-client:log-client") == (
        "cursor-vscode",
        "1.2.3",
    )


def test_mcp_request_log_binds_client_info_onto_later_tool_calls(caplog):
    _reset_store()
    client = _client_app()
    headers = {"authorization": "Bearer sk_car_host_bind_test"}
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        assert (
            client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "initialize",
                    "id": 1,
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "cursor-vscode", "version": "1.2.3"},
                    },
                },
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "method": "tools/call",
                    "id": 2,
                    "params": {"name": "text_to_speech", "arguments": {}},
                },
            ).status_code
            == 200
        )
    payloads = _mcp_request_payloads(caplog)
    assert payloads[-1]["rpc"] == "tools/call"
    assert payloads[-1]["tool"] == "text_to_speech"
    assert payloads[-1]["mcp_client"] == "cursor-vscode"
    assert payloads[-1]["mcp_client_version"] == "1.2.3"


def test_mcp_request_log_reads_client_info_from_stateless_tool_call(
    caplog, monkeypatch
):
    statsd = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    statsd.bind(("127.0.0.1", 0))
    statsd.settimeout(1)
    monkeypatch.setenv("DD_DOGSTATSD_URL", f"udp://127.0.0.1:{statsd.getsockname()[1]}")
    _reset_store()
    client = _client_app()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        client.post(
            "/mcp",
            headers={
                "authorization": "Bearer sk_car_stateless_test",
                MCP_PROTOCOL_VERSION_HEADER: "2026-07-28",
            },
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "id": 1,
                "params": {
                    "name": "text_to_speech",
                    "arguments": {},
                    "_meta": {
                        "io.modelcontextprotocol/clientInfo": {
                            "name": "codex",
                            "version": "0.9.0",
                        }
                    },
                },
            },
        )
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["tool"] == "text_to_speech"
    assert payload["mcp_client"] == "codex"
    assert payload["mcp_client_version"] == "0.9.0"
    metrics = [statsd.recv(4096) for _ in range(3)]
    statsd.close()
    tool_calls = [m for m in metrics if m.startswith(b"mcp.tool.calls:1|c|")]
    assert len(tool_calls) == 1
    assert b"mcp_client:codex" in tool_calls[0]


def test_mcp_request_log_records_tool_call(caplog):
    _reset_store()
    client = _client_app()
    body = {
        "jsonrpc": "2.0",
        "method": "tools/call",
        "id": 1,
        "params": {"name": "speech_to_text", "arguments": {"file_id": "file_123"}},
    }
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = client.post("/mcp", json=body)
    assert response.status_code == 200
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["rpc"] == "tools/call"
    assert payload["tool"] == "speech_to_text"
    assert payload["outcome"] == "ok"
    assert "file_123" not in json.dumps(payload)


def test_mcp_request_log_marks_tool_errors(caplog):
    _reset_store()

    async def _tool_error(_: Request) -> JSONResponse:
        return JSONResponse(
            {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": []}}
        )

    app = Starlette(routes=[Route("/mcp", endpoint=_tool_error, methods=["POST"])])
    app.add_middleware(McpRequestLogMiddleware)
    client = TestClient(app)
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {"name": "get_voice"},
            },
        )
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["tool"] == "get_voice"
    assert payload["outcome"] == "tool_error"


def test_mcp_request_log_skips_health(caplog):
    _reset_store()
    client = _client_app()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        assert client.get("/health").status_code == 200
    assert not _mcp_request_payloads(caplog)


def test_mcp_request_log_reports_origin_secret_and_cdn_without_value(
    caplog, monkeypatch
):
    _reset_store()
    monkeypatch.setenv("MCP_ORIGIN_SECRET", "origin-secret-test-value")
    client = _client_app()
    body = {"jsonrpc": "2.0", "method": "tools/list", "id": 1}
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        client.post(
            "/mcp",
            headers={
                "x-origin-secret": "origin-secret-test-value",
                "cf-ray": "abc-LHR",
            },
            json=body,
        )
        client.post("/mcp", json=body)
    payloads = _mcp_request_payloads(caplog)
    assert [p["origin_secret"] for p in payloads] == ["valid", "missing"]
    assert [p["via_cdn"] for p in payloads] == [True, False]
    assert not any("origin-secret-test-value" in r.getMessage() for r in caplog.records)


def _rejecting_app() -> TestClient:
    async def _unauthorized(_: Request) -> JSONResponse:
        return JSONResponse({"error": "invalid_token"}, status_code=401)

    app = Starlette(routes=[Route("/mcp", endpoint=_unauthorized, methods=["POST"])])
    app.add_middleware(McpRequestLogMiddleware)
    return TestClient(app)


def test_401_without_token_is_logged_as_missing(caplog, monkeypatch):
    _reset_store()
    reasons: list[str] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_auth_rejected",
        lambda reason, **_kw: reasons.append(reason),
    )
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = _rejecting_app().post(
            "/mcp", json={"jsonrpc": "2.0", "method": "initialize", "id": 1}
        )
    assert response.status_code == 401
    assert _mcp_request_payloads(caplog)[-1]["auth"] == "missing"
    assert reasons == ["missing"]


def test_401_with_unknown_token_is_logged_as_invalid(caplog, monkeypatch):
    _reset_store()
    reasons: list[str] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_auth_rejected",
        lambda reason, **_kw: reasons.append(reason),
    )
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        _rejecting_app().post(
            "/mcp",
            headers={"authorization": "Bearer stale-or-unknown-token"},
            json={"jsonrpc": "2.0", "method": "tools/list", "id": 1},
        )
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["auth"] == "invalid"
    assert "stale-or-unknown-token" not in json.dumps(payload)
    assert reasons == ["invalid"]


def test_report_auth_rejected_emits_tagged_count(monkeypatch):
    from cartesia_mcp.mcp_session_guard import report_auth_rejected

    sent: list[bytes] = []

    class _Sock:
        def setblocking(self, _flag: bool) -> None:
            return None

        def sendto(self, payload: bytes, _addr: tuple[str, int]) -> None:
            sent.append(payload)

        def close(self) -> None:
            return None

    monkeypatch.setenv("DD_DOGSTATSD_URL", "udp://127.0.0.1:8125")
    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.socket.socket",
        lambda *_args, **_kwargs: _Sock(),
    )
    report_auth_rejected("invalid", mcp_client="Cursor")
    report_auth_rejected("weird")
    assert b"mcp.auth.rejected:1|c|" in sent[0]
    assert b"reason:invalid" in sent[0]
    assert b"reason:invalid" in sent[1]


def _sse(*messages: dict) -> bytes:
    return b"".join(
        b"event: message\r\ndata: " + json.dumps(m).encode() + b"\r\n\r\n"
        for m in messages
    )


def test_sse_tool_call_outcome_uses_final_response():
    from cartesia_mcp.mcp_request_log import sse_tool_call_outcome

    progress = {"jsonrpc": "2.0", "method": "notifications/progress", "params": {}}
    ok = {"jsonrpc": "2.0", "id": 1, "result": {"content": [], "isError": False}}
    tool_error = {"jsonrpc": "2.0", "id": 1, "result": {"isError": True}}
    rpc_error = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602}}
    assert sse_tool_call_outcome(200, _sse(progress, ok)) == "ok"
    assert sse_tool_call_outcome(200, _sse(progress, tool_error)) == "tool_error"
    assert sse_tool_call_outcome(200, _sse(rpc_error)) == "rpc_error"
    assert sse_tool_call_outcome(200, _sse(progress)) == "unknown"
    assert sse_tool_call_outcome(200, b"data: not json\n\n") == "unknown"
    assert sse_tool_call_outcome(200, None) == "unknown"
    assert sse_tool_call_outcome(500, _sse(ok)) == "http_error"


def _streaming_app(stream: bytes) -> TestClient:
    from starlette.responses import StreamingResponse

    async def _stream(_: Request) -> StreamingResponse:
        async def body():
            # Two chunks, split mid-event, like a real SSE writer.
            yield stream[:10]
            yield stream[10:]

        return StreamingResponse(body(), media_type="text/event-stream")

    app = Starlette(routes=[Route("/mcp", endpoint=_stream, methods=["POST"])])
    app.add_middleware(McpRequestLogMiddleware)
    return TestClient(app)


def test_streamed_tool_call_is_classified_and_timed(caplog, monkeypatch):
    _reset_store()
    calls: list[tuple[str, str, float]] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_tool_call",
        lambda tool, outcome, ms, **_kw: calls.append((tool, outcome, ms)),
    )
    stream = _sse(
        {"jsonrpc": "2.0", "method": "notifications/progress", "params": {}},
        {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": []}},
    )
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = _streaming_app(stream).post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "text_to_speech", "arguments": {}},
            },
        )
    assert response.content == stream
    assert [c[:2] for c in calls] == [("text_to_speech", "tool_error")]
    assert calls[0][2] >= 0
    payload = _mcp_request_payloads(caplog)[-1]
    assert payload["outcome"] == "tool_error"
    assert payload["tool"] == "text_to_speech"
    assert isinstance(payload["duration_ms"], int)


def test_json_tool_call_is_timed(monkeypatch):
    _reset_store()
    durations: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_tool_call",
        lambda tool, outcome, _ms, **_kw: durations.append((tool, outcome)),
    )
    _client_app().post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "list_voices", "arguments": {}},
        },
    )
    assert durations == [("list_voices", "ok")]


_TOOLS_CALL = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {"name": "get_agent_call_logs", "arguments": {}},
}


def _large_ok_stream() -> bytes:
    text = "x" * 300_000
    result = {"content": [{"type": "text", "text": text}], "isError": False}
    return _sse({"jsonrpc": "2.0", "id": 1, "result": result})


def test_large_streamed_result_is_still_classified(monkeypatch):
    _reset_store()
    calls: list[str] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_tool_call",
        lambda _tool, outcome, _ms, **_kw: calls.append(outcome),
    )
    stream = _large_ok_stream()
    response = _streaming_app(stream).post("/mcp", json=_TOOLS_CALL)
    assert response.content == stream
    assert calls == ["ok"]


def test_streamed_result_over_the_cap_is_sent_in_full_but_unclassified(monkeypatch):
    _reset_store()
    calls: list[str] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_tool_call",
        lambda _tool, outcome, _ms, **_kw: calls.append(outcome),
    )
    monkeypatch.setattr("cartesia_mcp.mcp_request_log.MAX_BUFFERED_BODY_BYTES", 1000)
    stream = _large_ok_stream()
    response = _streaming_app(stream).post("/mcp", json=_TOOLS_CALL)
    assert response.content == stream
    assert calls == ["unknown"]


def test_observe_stream_reports_once_on_disconnect_and_times_the_last_chunk():
    import asyncio

    from cartesia_mcp.mcp_request_log import _observe_stream

    async def chunks():
        yield b"data: one\n\n"
        yield b"data: two\n\n"

    async def read(stop_after: int) -> list[tuple[bytes | None, float]]:
        done: list[tuple[bytes | None, float]] = []
        stream = _observe_stream(chunks(), lambda data, at: done.append((data, at)))
        started = time.monotonic()
        seen = 0
        async for _ in stream:
            seen += 1
            if seen == stop_after:
                await asyncio.sleep(0.2)
                break
        await stream.aclose()
        assert len(done) == 1
        assert done[0][1] - started < 0.1
        return done

    assert asyncio.run(read(1))[0][0] == b"data: one\n\n"
    assert asyncio.run(read(2))[0][0] == b"data: one\n\ndata: two\n\n"


def test_every_mcp_response_is_counted(monkeypatch):
    _reset_store()
    calls: list[tuple[int, dict]] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.report_http_request",
        lambda status, **kw: calls.append((status, kw)),
    )
    _rejecting_app().post(
        "/mcp",
        headers={"mcp-protocol-version": "2025-11-25"},
        json={"jsonrpc": "2.0", "method": "initialize", "id": 1},
    )
    assert calls == [
        (
            401,
            {
                "method": "POST",
                "rpc": "initialize",
                "auth": "missing",
                "protocol_version": "2025-11-25",
                "mcp_client": None,
            },
        )
    ]


def test_report_http_request_bounds_tags(monkeypatch):
    from cartesia_mcp.mcp_session_guard import report_http_request

    sent: list[bytes] = []

    class _Sock:
        def setblocking(self, _flag: bool) -> None:
            return None

        def sendto(self, payload: bytes, _addr: tuple[str, int]) -> None:
            sent.append(payload)

        def close(self) -> None:
            return None

    monkeypatch.setenv("DD_DOGSTATSD_URL", "udp://127.0.0.1:8125")
    monkeypatch.setattr(
        "cartesia_mcp.mcp_session_guard.socket.socket",
        lambda *_args, **_kwargs: _Sock(),
    )
    report_http_request(
        404,
        method="POST",
        rpc="tools/call",
        auth="oauth",
        protocol_version="2025-11-25",
        mcp_client="Cursor",
    )
    report_http_request(
        405,
        method="PROPFIND",
        rpc="x" * 100,
        auth="weird",
        protocol_version="latest",
    )
    report_http_request(
        200, method="GET", rpc=None, auth="api_key", protocol_version=None
    )
    first, second, third = (p.decode() for p in sent)
    assert first.startswith("mcp.http.requests:1|c|")
    for tag in (
        "status:404",
        "status_class:4xx",
        "method:POST",
        "rpc:tools/call",
        "auth:oauth",
        "protocol_version:2025-11-25",
    ):
        assert tag in first
    for tag in (
        "status:405",
        "method:other",
        "rpc:other",
        "auth:other",
        "protocol_version:other",
    ):
        assert tag in second
    for tag in ("rpc:none", "protocol_version:none", "status_class:2xx"):
        assert tag in third


def test_ok_tool_call_records_activity_for_the_org(monkeypatch):
    _reset_store()
    token = _mint_oauth_token()
    seen: list[tuple] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcp_request_log.record_successful_tool_call",
        lambda owner, client, **kw: seen.append((owner, client, kw)),
    )
    _client_app().post(
        "/mcp",
        headers={"authorization": f"Bearer {token}"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "list_voices", "arguments": {}},
        },
    )
    assert len(seen) == 1 and seen[0][0]
    assert seen[0][2]["tool"] == "list_voices" and seen[0][2]["user_id"]


def test_viewer_region_is_trusted_only_with_the_origin_secret(monkeypatch):
    from cartesia_mcp.mcp_request_log import viewer_region

    monkeypatch.setenv("MCP_ORIGIN_SECRET", "origin-secret-test-value")

    def region(headers: dict[str, str]) -> str | None:
        scope = {
            "type": "http",
            "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
        }
        return viewer_region(Request(scope))

    cdn = {"x-origin-secret": "origin-secret-test-value", "cf-ipcountry": "US"}
    assert region({**cdn, "cloudfront-viewer-country-region": "CA"}) == "US-CA"
    assert region(cdn) == "US"
    assert (
        region({"cf-ipcountry": "US", "cloudfront-viewer-country-region": "CA"}) is None
    )
