"""Log org/user/client, JSON-RPC method, and tool-call outcome for hosted /mcp."""

from __future__ import annotations

import hmac
import json
import logging
import os
import re
import time
import typing
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from mcp.server.streamable_http import MCP_SESSION_ID_HEADER
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from cartesia_mcp.credentials import looks_like_cartesia_api_key
from cartesia_mcp.mcp_activity import record_successful_tool_call
from cartesia_mcp.mcp_host_client import (
    durable_host_client_key,
    remember_host_client,
    resolve_host_client,
)
from cartesia_mcp.mcp_http import (
    MAX_BUFFERED_BODY_BYTES,
    bearer_token,
    buffered_json_body,
    is_mcp_path,
    jsonrpc_client_info_from_body,
    jsonrpc_method_from_body,
    jsonrpc_tool_name_from_body,
    redirect_fingerprint,
    request_protocol_version,
    request_user_agent,
)
from cartesia_mcp.mcp_session_guard import (
    bound_session_count,
    report_auth_rejected,
    report_http_request,
    report_tool_call,
)
from cartesia_mcp.oauth_store import oauth_store

logger = logging.getLogger("cartesia_mcp.mcp")


@dataclass(frozen=True)
class McpRequestIdentity:
    auth: str  # missing, invalid, api_key or oauth
    owner_id: str | None = None
    user_id: str | None = None
    client_name: str | None = None
    oauth_redirect: str | None = None


def mcp_request_identity(request: Request) -> McpRequestIdentity:
    token = bearer_token(request)
    if token is None:
        # Normal first step of OAuth: the client is challenged with a 401.
        return McpRequestIdentity(auth="missing")
    stored = oauth_store.resolve_mcp_access_token(token)
    if stored is not None:
        client = oauth_store.get_client(stored.client_id)
        oauth_redirect = None
        client_name = None
        if client is not None:
            client_name = client.client_name
            if client.redirect_uris:
                oauth_redirect = redirect_fingerprint(client.redirect_uris[0])
        return McpRequestIdentity(
            owner_id=stored.owner_id,
            user_id=stored.user_id,
            client_name=client_name,
            oauth_redirect=oauth_redirect,
            auth="oauth",
        )
    if looks_like_cartesia_api_key(token):
        return McpRequestIdentity(auth="api_key")
    # Unknown, revoked or expired MCP access token: the client must refresh or sign in
    # again. Expired tokens are not told apart; the store drops them at expiry.
    return McpRequestIdentity(auth="invalid")


def _payload_outcome(payload: object) -> str:
    if isinstance(payload, list):
        payload = payload[0] if payload and isinstance(payload[0], dict) else None
    if not isinstance(payload, dict):
        return "unknown"
    error = payload.get("error")
    if isinstance(error, dict):
        return "rpc_error"
    result = payload.get("result")
    if isinstance(result, dict) and result.get("isError") is True:
        return "tool_error"
    return "ok"


def tool_call_outcome(status: int, body: bytes | None) -> str:
    """Classify a JSON tools/call HTTP response."""
    if status >= 400:
        return "http_error"
    if not body:
        return "unknown"
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return "unknown"
    return _payload_outcome(payload)


def sse_tool_call_outcome(status: int, stream: bytes | None) -> str:
    """Classify a streamed (text/event-stream) tools/call response.

    The stream may carry progress notifications before the JSON-RPC response;
    the last message with a ``result`` or ``error`` decides the outcome.
    """
    if status >= 400:
        return "http_error"
    if not stream:
        return "unknown"
    text = stream.decode("utf-8", errors="replace").replace("\r\n", "\n")
    outcome = "unknown"
    for event in text.split("\n\n"):
        data = "\n".join(
            line[5:].lstrip(" ")
            for line in event.split("\n")
            if line.startswith("data:")
        )
        if not data:
            continue
        try:
            payload = json.loads(data)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and ("result" in payload or "error" in payload):
            outcome = _payload_outcome(payload)
    return outcome


def _observe_stream(
    iterator: AsyncIterator[bytes],
    on_done: Callable[[bytes | None, float], None],
) -> AsyncIterator[bytes]:
    """Pass a streamed body through unchanged and hand the bytes seen to on_done.

    Bytes past MAX_BUFFERED_BODY_BYTES are still sent but not kept; on_done then
    gets None. on_done also gets when the last chunk left the app, taken before
    it is sent so a slow reader doesn't count. It runs once, also when the
    client disconnects mid-stream.
    """

    async def wrapped() -> AsyncIterator[bytes]:
        kept: list[bytes] = []
        total = 0
        overflow = False
        last_chunk_at = time.monotonic()
        try:
            async for chunk in iterator:
                last_chunk_at = time.monotonic()
                piece = chunk.encode() if isinstance(chunk, str) else bytes(chunk)
                if not overflow:
                    total += len(piece)
                    if total > MAX_BUFFERED_BODY_BYTES:
                        overflow = True
                        kept.clear()
                    else:
                        kept.append(piece)
                yield piece
        finally:
            on_done(None if overflow else b"".join(kept), last_chunk_at)

    return wrapped()


ORIGIN_SECRET_HEADER = "x-origin-secret"


def origin_secret_check(request: Request) -> str:
    expected = os.environ.get("MCP_ORIGIN_SECRET", "")
    if not expected:
        return "unconfigured"
    presented = request.headers.get(ORIGIN_SECRET_HEADER, "")
    if not presented:
        return "missing"
    return "valid" if hmac.compare_digest(presented, expected) else "invalid"


_COUNTRY = re.compile(r"^[A-Z]{2}$")
_STATE = re.compile(r"^[A-Z0-9]{1,3}$")


def viewer_region(request: Request) -> str | None:
    """Caller location as ``US-CA`` or ``DE``, from Cloudflare headers trusted only with the origin secret."""
    if origin_secret_check(request) != "valid":
        return None
    country = request.headers.get("cf-ipcountry", "").strip().upper()
    if not _COUNTRY.fullmatch(country):
        return None
    state = request.headers.get("cloudfront-viewer-country-region", "").strip().upper()
    return f"{country}-{state}" if _STATE.fullmatch(state) else country


class McpRequestLogMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        if not is_mcp_path(request.url.path):
            return await call_next(request)

        started = time.monotonic()
        rpc_method: str | None = None
        tool_name: str | None = None
        request_client = None
        if request.method == "POST":
            body = await request.body()
            rpc_method = jsonrpc_method_from_body(body)
            if rpc_method == "tools/call":
                tool_name = jsonrpc_tool_name_from_body(body) or "other"
            request_client = jsonrpc_client_info_from_body(body)

        request_session = request.headers.get(MCP_SESSION_ID_HEADER)
        credential_key = durable_host_client_key(request)
        bound = resolve_host_client(
            session_id=request_session,
            credential_key=credential_key,
        )
        identity = mcp_request_identity(request)
        response = await call_next(request)

        if rpc_method == "initialize" and request_client is not None:
            created_session = response.headers.get(MCP_SESSION_ID_HEADER)
            remember_host_client(
                request_client,
                session_id=created_session or request_session,
                credential_key=credential_key,
            )
            host = request_client
        else:
            host = (
                request_client
                or bound
                or resolve_host_client(
                    session_id=response.headers.get(MCP_SESSION_ID_HEADER)
                    or request_session,
                    credential_key=credential_key,
                )
            )

        mcp_client = host.name if host is not None else None
        mcp_client_version = host.version if host is not None else None

        if response.status_code == 401:
            report_auth_rejected(identity.auth, mcp_client=mcp_client)
        report_http_request(
            response.status_code,
            method=request.method,
            rpc=rpc_method,
            auth=identity.auth,
            protocol_version=request_protocol_version(request),
            mcp_client=mcp_client,
        )
        fields: dict[str, object] = {
            "event": "mcp_request",
            "method": request.method,
            "rpc": rpc_method,
            "owner_id": identity.owner_id,
            "user_id": identity.user_id,
            "client_name": identity.client_name,
            "oauth_redirect": identity.oauth_redirect,
            "mcp_client": mcp_client,
            "mcp_client_version": mcp_client_version,
            "user_agent": request_user_agent(request),
            "protocol_version": request_protocol_version(request),
            "auth": identity.auth,
            "status": response.status_code,
            "sessions": bound_session_count(),
            "via_cdn": "cf-ray" in request.headers,
            "origin_secret": origin_secret_check(request),
        }

        def finish(outcome: str | None, finished_at: float | None = None) -> None:
            if tool_name is not None and outcome is not None:
                duration_ms = ((finished_at or time.monotonic()) - started) * 1000
                report_tool_call(tool_name, outcome, duration_ms, mcp_client=mcp_client)
                fields["tool"] = tool_name
                fields["outcome"] = outcome
                fields["duration_ms"] = round(duration_ms)
                if outcome == "ok":
                    record_successful_tool_call(
                        identity.owner_id,
                        mcp_client,
                        user_id=identity.user_id,
                        tool=tool_name,
                        region=viewer_region(request),
                    )
            logger.info(json.dumps(fields, separators=(",", ":")))

        if tool_name is None:
            finish(None)
            return response

        content_type = response.headers.get("content-type", "")
        iterator = getattr(response, "body_iterator", None)
        if "text/event-stream" in content_type and iterator is not None:
            # Streamed result: log when the stream ends, once the outcome is known.
            status = response.status_code
            # BaseHTTPMiddleware hands back a streaming response with body_iterator.
            typing.cast(typing.Any, response).body_iterator = _observe_stream(
                iterator,
                lambda data, ended: finish(sse_tool_call_outcome(status, data), ended),
            )
            return response

        body, response = await buffered_json_body(response)
        finish(tool_call_outcome(response.status_code, body))
        return response
