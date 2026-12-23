"""Cartesia API failures behind tool calls are counted by status."""

import httpx
import pytest
from cartesia import APIConnectionError, APIStatusError
from mcp.server.mcpserver.exceptions import ToolError

from cartesia_mcp.mcpserver import _api_errors_as_tool_errors

_REQUEST = httpx.Request("GET", "https://api.cartesia.ai/voices")


def _status_error(status: int, body: object) -> APIStatusError:
    return APIStatusError(
        "error", response=httpx.Response(status, request=_REQUEST), body=body
    )


def test_api_status_error_is_counted_with_status_and_code(monkeypatch):
    seen: list[tuple] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcpserver.report_upstream_error",
        lambda tool, status, **kw: seen.append((tool, status, kw.get("error_code"))),
    )

    def list_voices():
        raise _status_error(402, {"error_code": "insufficient_credits"})

    with pytest.raises(ToolError):
        _api_errors_as_tool_errors(list_voices)()
    assert seen == [("list_voices", 402, "insufficient_credits")]


def test_401_forgets_hosted_credential_and_asks_to_reconnect(monkeypatch):
    seen: list[bool] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcpserver.report_upstream_error",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        "cartesia_mcp.credential_lifecycle.forget_hosted_session_client_credential",
        lambda: seen.append(True) or True,
    )

    def list_voices():
        raise _status_error(401, {})

    with pytest.raises(ToolError) as exc_info:
        _api_errors_as_tool_errors(list_voices)()
    assert seen == [True]
    assert "reconnect Cartesia MCP" in str(exc_info.value)


def test_connection_error_is_counted_without_status(monkeypatch):
    seen: list[tuple] = []
    monkeypatch.setattr(
        "cartesia_mcp.mcpserver.report_upstream_error",
        lambda tool, status, **kw: seen.append((tool, status)),
    )

    def tts():
        raise APIConnectionError(request=_REQUEST)

    with pytest.raises(ToolError):
        _api_errors_as_tool_errors(tts, "text_to_speech")()
    assert seen == [("text_to_speech", None)]


def test_report_upstream_error_bounds_tags(monkeypatch):
    from cartesia_mcp.mcp_session_guard import report_upstream_error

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
    report_upstream_error("list_voices", 402, error_code="Insufficient_Credits")
    report_upstream_error("text_to_speech", None)
    report_upstream_error("list_voices", 400, error_code="has spaces & stuff")
    first, second, third = (p.decode() for p in sent)
    assert first.startswith("mcp.tool.upstream_errors:1|c|")
    for tag in (
        "tool:list_voices",
        "status:402",
        "status_class:4xx",
        "error_code:insufficient_credits",
    ):
        assert tag in first
    for tag in ("status:connection", "status_class:connection", "error_code:none"):
        assert tag in second
    assert "error_code:other" in third
