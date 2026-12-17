"""Tests for hosted OAuth step outcome logging."""

import json
import logging

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.mcp_session_guard import report_oauth_step
from cartesia_mcp.oauth_request_log import OAuthRequestLogMiddleware, oauth_step


def _payloads(caplog) -> list[dict]:
    out = []
    for record in caplog.records:
        message = record.getMessage()
        if message.startswith("{") and json.loads(message).get("event") == "mcp_oauth":
            out.append(json.loads(message))
    return out


async def _token(request: Request) -> JSONResponse:
    form = await request.form()
    if form.get("code") == "bad":
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "expired"}, status_code=400
        )
    return JSONResponse({"access_token": "secret-access", "token_type": "Bearer"})


async def _authorize(request: Request) -> RedirectResponse:
    if request.query_params.get("state") == "deny":
        return RedirectResponse("https://client.example/cb?error=access_denied", 302)
    return RedirectResponse("https://play.example/mcp/connect?session=s", 302)


async def _register(_: Request) -> JSONResponse:
    return JSONResponse({"error": "invalid_redirect_uri"}, status_code=400)


async def _other(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


def _client() -> TestClient:
    app = Starlette(
        routes=[
            Route("/token", endpoint=_token, methods=["POST"]),
            Route("/authorize", endpoint=_authorize, methods=["GET", "POST"]),
            Route("/register", endpoint=_register, methods=["POST"]),
            Route("/health", endpoint=_other, methods=["GET"]),
        ]
    )
    app.add_middleware(OAuthRequestLogMiddleware)
    return TestClient(app, follow_redirects=False)


def test_oauth_step_matches_known_paths_only():
    assert oauth_step("/token") == "token"
    assert oauth_step("/token/") == "token"
    assert oauth_step("/internal/oauth/complete") == "connect_complete"
    assert oauth_step("/mcp") is None


def test_token_error_logs_oauth_error_code_without_secrets(caplog):
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = _client().post(
            "/token",
            data={
                "grant_type": "authorization_code",
                "code": "bad",
                "client_id": "c1",
                "code_verifier": "verifier-secret",
            },
        )
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_grant"
    [payload] = _payloads(caplog)
    assert payload["step"] == "token"
    assert payload["outcome"] == "error"
    assert payload["error"] == "invalid_grant"
    assert payload["grant_type"] == "authorization_code"
    assert payload["client_id"] == "c1"
    logged = caplog.text
    assert "verifier-secret" not in logged
    assert '"code":' not in logged


def test_token_success_logs_ok_and_keeps_body(caplog):
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = _client().post(
            "/token", data={"grant_type": "refresh_token", "client_id": "c1"}
        )
    assert response.json()["access_token"] == "secret-access"
    [payload] = _payloads(caplog)
    assert payload["outcome"] == "ok"
    assert payload["error"] is None
    assert payload["grant_type"] == "refresh_token"
    assert "secret-access" not in caplog.text


def test_authorize_redirect_error_is_logged(caplog):
    client = _client()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        ok = client.get("/authorize", params={"client_id": "c1", "state": "x"})
        denied = client.get("/authorize", params={"client_id": "c1", "state": "deny"})
    assert ok.status_code == 302
    assert denied.status_code == 302
    first, second = _payloads(caplog)
    assert first["outcome"] == "ok"
    assert second["outcome"] == "error"
    assert second["error"] == "access_denied"
    assert first["grant_type"] is None


def test_register_error_and_non_oauth_paths(caplog):
    client = _client()
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        client.post("/register", json={"redirect_uris": ["https://bad.example"]})
        client.get("/health")
    [payload] = _payloads(caplog)
    assert payload["step"] == "register"
    assert payload["error"] == "invalid_redirect_uri"
    assert payload["status"] == 400


def test_middleware_reports_oauth_step_metric(monkeypatch):
    calls: list[tuple] = []
    monkeypatch.setattr(
        "cartesia_mcp.oauth_request_log.report_oauth_step",
        lambda step, outcome, **kw: calls.append((step, outcome, kw["error"])),
    )
    _client().post("/token", data={"grant_type": "authorization_code", "code": "bad"})
    assert calls == [("token", "error", "invalid_grant")]


def test_report_oauth_step_emits_tagged_count(monkeypatch):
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
    report_oauth_step("token", "error", error="invalid_grant")
    report_oauth_step("authorize", "ok")
    report_oauth_step("register", "error", error="Weird Error!")
    assert b"mcp.oauth.steps:1|c|" in sent[0]
    assert b"step:token" in sent[0]
    assert b"error:invalid_grant" in sent[0]
    assert b"error:none" in sent[1]
    assert b"error:other" in sent[2]


def test_failed_register_names_the_client_and_redirect_host(caplog):
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        _client().post(
            "/register",
            json={
                "client_name": "Cursor",
                "redirect_uris": ["https://evil.example/callback?x=1"],
            },
        )
    payload = _payloads(caplog)[-1]
    assert payload["error"] == "invalid_redirect_uri"
    assert payload["client_name"] == "Cursor"
    assert payload["redirect"] == "https://evil.example"


def test_connect_complete_names_the_pending_client(caplog):
    from mcp.server.auth.provider import AuthorizationParams
    from mcp.shared.auth import OAuthClientInformationFull
    from pydantic import AnyUrl

    from cartesia_mcp.oauth_store import MemoryBackend, oauth_store

    oauth_store.use_backend(MemoryBackend())
    oauth_store.clear()
    oauth_store.register_client(
        OAuthClientInformationFull(
            client_id="c-connect",
            client_secret=None,
            redirect_uris=[AnyUrl("cursor://callback")],
            client_name="Cursor",
            token_endpoint_auth_method="none",
        )
    )
    session_id, connect_token = oauth_store.create_pending_session(
        "c-connect",
        AuthorizationParams(
            state="s",
            scopes=["mcp"],
            code_challenge="challenge",
            redirect_uri=AnyUrl("cursor://callback"),
            redirect_uri_provided_explicitly=True,
            resource=None,
        ),
    )

    async def _complete(_: Request) -> JSONResponse:
        oauth_store.pop_pending(session_id)
        return JSONResponse({"redirect_url": "cursor://callback?code=x"})

    app = Starlette(
        routes=[Route("/internal/oauth/complete", endpoint=_complete, methods=["POST"])]
    )
    app.add_middleware(OAuthRequestLogMiddleware)
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        TestClient(app).post(
            "/internal/oauth/complete",
            json={
                "session_id": session_id,
                "connect_token": connect_token,
                "cartesia_credential": "sk_car_secretvalue",
            },
        )
    payload = _payloads(caplog)[-1]
    assert payload["step"] == "connect_complete"
    assert payload["client_id"] == "c-connect"
    assert payload["client_name"] == "Cursor"
    assert "sk_car_secretvalue" not in json.dumps(payload)
    assert connect_token not in json.dumps(payload)


def test_successful_register_logs_the_issued_client_id(caplog):
    async def _registered(_: Request) -> JSONResponse:
        return JSONResponse(
            {"client_id": "issued-123", "client_secret": "never-logged"},
            status_code=201,
        )

    app = Starlette(routes=[Route("/register", endpoint=_registered, methods=["POST"])])
    app.add_middleware(OAuthRequestLogMiddleware)
    with caplog.at_level(logging.INFO, logger="cartesia_mcp.mcp"):
        response = TestClient(app).post(
            "/register",
            json={"client_name": "Cursor", "redirect_uris": ["cursor://cb"]},
        )
    assert response.json()["client_id"] == "issued-123"
    payload = _payloads(caplog)[-1]
    assert payload["outcome"] == "ok"
    assert payload["client_id"] == "issued-123"
    assert payload["client_name"] == "Cursor"
    assert "never-logged" not in json.dumps(payload)
