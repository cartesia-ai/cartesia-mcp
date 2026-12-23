"""Hosted Streamable HTTP MCP server configuration and routes."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
from typing import Any

from mcp.server.auth.middleware.bearer_auth import RequireAuthMiddleware
from mcp.server.auth.routes import (
    build_resource_metadata_url,
    create_protected_resource_routes,
)
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.mcpserver import MCPServer
from mcp.server.streamable_http_manager import StreamableHTTPASGIApp
from pydantic import AnyHttpUrl
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
from starlette.routing import Route

from cartesia_mcp.branding import (
    DOCS_URL,
    ICON_PNG_PATH,
    ICON_SVG_FILE,
    SERVER_DESCRIPTION,
)
from cartesia_mcp.claude_path import CLAUDE_MCP_PATH
from cartesia_mcp.config import env_or_none
from cartesia_mcp.mcp_session_guard import (
    MCP_MAX_CONCURRENT_SESSIONS,
    bound_session_count,
    report_session_metrics,
)
from cartesia_mcp.oauth_provider import CartesiaOAuthProvider
from cartesia_mcp.oauth_store import configure_oauth_store_from_env

_ICON_CACHE_HEADERS = {"Cache-Control": "public, max-age=86400"}

# Favicon scrapers (e.g. Google s2, client connector lists) read <link rel="icon"> from "/".
_INDEX_HTML = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cartesia MCP</title>
<meta name="description" content="{SERVER_DESCRIPTION}">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="icon" href="/icon.png" type="image/png" sizes="512x512">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:title" content="Cartesia MCP">
<meta property="og:description" content="{SERVER_DESCRIPTION}">
<meta property="og:image" content="/icon.png">
</head>
<body>
<h1>Cartesia MCP</h1>
<p>{SERVER_DESCRIPTION}. Connect your MCP client to <code>/mcp</code>.</p>
<p><a href="{DOCS_URL}">Documentation</a></p>
</body>
</html>
"""


def hosted_enabled() -> bool:
    value = env_or_none("MCP_HOSTED")
    if value is None:
        return False
    return value.lower() in ("1", "true", "yes", "on")


def configure_hosted_oauth_store() -> None:
    """Require Redis and encryption keys for hosted OAuth state (fail closed if missing)."""
    configure_oauth_store_from_env(
        hosted=True,
        redis_url=env_or_none("REDIS_URL"),
        encryption_keys=env_or_none("MCP_CREDENTIAL_ENCRYPTION_KEYS"),
    )


def server_public_url() -> str:
    return (env_or_none("MCP_SERVER_URL") or "http://127.0.0.1:8000").rstrip("/")


def mcp_resource_url() -> str:
    return f"{server_public_url()}/mcp"


def playground_public_url() -> str:
    return (env_or_none("PLAYGROUND_URL") or "https://play.cartesia.ai").rstrip("/")


def internal_secret() -> str | None:
    return env_or_none("MCP_INTERNAL_SECRET")


def _backend_url() -> str:
    return (env_or_none("BACKEND_URL") or "https://backend.cartesia.ai").rstrip("/")


def feedback_url() -> str:
    return f"{_backend_url()}/mcp/feedback"


def activity_url() -> str:
    return f"{_backend_url()}/mcp/activity"


def hosted_bind_host() -> str:
    return "0.0.0.0"


def hosted_bind_port() -> int:
    return int(env_or_none("PORT") or "8000")


def hosted_server_kwargs() -> dict[str, Any]:
    """Constructor kwargs for MCPServer (auth only; transport moved to the app factory)."""
    mcp_url = server_public_url()
    provider = CartesiaOAuthProvider(
        playground_url=playground_public_url(),
        mcp_server_url=mcp_url,
    )
    return {
        "auth_server_provider": provider,
        "auth": AuthSettings(
            issuer_url=AnyHttpUrl(mcp_url),
            resource_server_url=AnyHttpUrl(mcp_resource_url()),
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=["mcp"],
                default_scopes=["mcp"],
            ),
            required_scopes=["mcp"],
        ),
    }


def hosted_streamable_http_kwargs() -> dict[str, Any]:
    """Kwargs for MCPServer.streamable_http_app().

    ``host="0.0.0.0"`` keeps DNS-rebinding auto-protection off so public Host
    headers like mcp.cartesia.ai are accepted (v2 defaults host to 127.0.0.1).

    Stateless: every request is served on its own and no ``Mcp-Session-Id`` is
    issued, so any replica can serve any request. Stateful in-memory sessions
    broke once hosted MCP ran more than one replica: a session opened on one
    replica got 404 when the next request reached another.

    Stateless mode in the SDK accepts ``GET /mcp`` and then closes the stream at
    once, which sent some clients into a reconnect loop (#82).
    ``StatelessMcpMiddleware`` answers GET and DELETE with 405 instead, which the
    Streamable HTTP spec defines as "no server-initiated stream here".
    """
    return {
        "streamable_http_path": "/mcp",
        "stateless_http": True,
        "host": hosted_bind_host(),
    }


def _authorized_internal(request: Request) -> bool:
    secret = internal_secret()
    if not secret:
        return False
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    token = auth[7:]
    return hmac.compare_digest(token, secret)


async def health(_: Request) -> Response:
    sessions = bound_session_count()
    report_session_metrics(sessions)
    return JSONResponse(
        {
            "status": "ok",
            "sessions": sessions,
            "session_cap": MCP_MAX_CONCURRENT_SESSIONS,
        }
    )


async def openai_apps_challenge(_: Request) -> Response:
    """Plain-text OpenAI Plugins domain-verification challenge.

    Portal Connect MCP shows a token; set OPENAI_APPS_CHALLENGE to that exact
    string (no JSON / quotes). Returns 404 until configured.
    """
    token = env_or_none("OPENAI_APPS_CHALLENGE")
    if not token:
        return Response("Not Found", status_code=404, media_type="text/plain")
    return Response(token, media_type="text/plain; charset=utf-8")


async def icon_png(_: Request) -> Response:
    return FileResponse(
        ICON_PNG_PATH,
        media_type="image/png",
        headers=_ICON_CACHE_HEADERS,
    )


async def icon_svg(_: Request) -> Response:
    return FileResponse(
        ICON_SVG_FILE,
        media_type="image/svg+xml",
        headers=_ICON_CACHE_HEADERS,
    )


async def index(_: Request) -> Response:
    return HTMLResponse(_INDEX_HTML, headers=_ICON_CACHE_HEADERS)


async def oauth_internal_complete(request: Request) -> Response:
    if not _authorized_internal(request):
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    body = await request.json()
    session_id = body.get("session_id")
    connect_token = body.get("connect_token")
    cartesia_credential = body.get("cartesia_credential")
    reuse_credential = body.get("reuse_credential") is True
    completing_owner_id = body.get("completing_owner_id")
    completing_user_id = body.get("completing_user_id")
    cartesia_admin_credential = body.get("cartesia_admin_credential")
    has_new_credential = isinstance(cartesia_credential, str) and bool(
        cartesia_credential
    )
    missing_ids = (
        not isinstance(session_id, str)
        or not session_id
        or not isinstance(connect_token, str)
        or not connect_token
        or not isinstance(completing_owner_id, str)
        or not completing_owner_id
        or not isinstance(completing_user_id, str)
        or not completing_user_id
    )
    # Exactly one of a new bearer or reuse. Sending both, or neither, is rejected.
    if missing_ids or reuse_credential == has_new_credential:
        return JSONResponse({"error": "invalid_request"}, status_code=400)

    from cartesia_mcp.oauth_store import oauth_store

    provider = CartesiaOAuthProvider(
        playground_url=playground_public_url(),
        mcp_server_url=server_public_url(),
    )

    completed = oauth_store.get_completed_session(
        session_id,
        connect_token,
        completing_owner_id,
        completing_user_id,
    )
    if completed is not None:
        if completed.cartesia_credential:
            oauth_store.remember_client_credential(
                completing_owner_id,
                completed.client_id,
                completed.cartesia_credential,
            )
        try:
            redirect_url = provider.build_resume_redirect(session_id, completed)
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return JSONResponse({"redirect_url": redirect_url})

    if reuse_credential:
        try:
            pending_for_client = oauth_store.get_pending_session(
                session_id,
                connect_token,
            )
        except KeyError:
            return JSONResponse({"error": "unknown_session"}, status_code=404)
        cartesia_credential = oauth_store.get_client_credential(
            completing_owner_id,
            pending_for_client.client_id,
        )
        if not cartesia_credential:
            return JSONResponse({"error": "credential_not_found"}, status_code=404)
        from cartesia import APIConnectionError, APIStatusError

        from cartesia_mcp.credential_lifecycle import (
            validate_reusable_cartesia_credential,
        )

        try:
            reusable = await asyncio.to_thread(
                validate_reusable_cartesia_credential, cartesia_credential
            )
        except (APIConnectionError, APIStatusError):
            return JSONResponse(
                {"error": "credential_validation_unavailable"},
                status_code=503,
            )
        if not reusable:
            # Use the existing product remint contract. Do not delete the cached
            # value: another reconnect may already have replaced it. Successful
            # completion with a new credential overwrites it below.
            return JSONResponse({"error": "credential_not_found"}, status_code=404)

    try:
        pending = oauth_store.attach_credential(
            session_id,
            connect_token,
            cartesia_credential,
            completing_owner_id=completing_owner_id,
            completing_user_id=completing_user_id,
            cartesia_admin_credential=cartesia_admin_credential,
        )
        redirect_url = provider.build_resume_redirect(session_id, pending)
    except KeyError:
        return JSONResponse({"error": "unknown_session"}, status_code=404)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    if pending.cartesia_credential:
        oauth_store.remember_client_credential(
            completing_owner_id,
            pending.client_id,
            pending.cartesia_credential,
        )
    oauth_store.remember_completed_session(
        session_id,
        connect_token,
        completing_owner_id,
        completing_user_id,
        pending,
    )
    try:
        oauth_store.pop_pending(session_id)
    except KeyError:
        pass
    return JSONResponse({"redirect_url": redirect_url})


async def oauth_internal_session(request: Request) -> Response:
    """Return pending OAuth client_name + redirect_uri for the Connect UI."""
    if not _authorized_internal(request):
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    body = await request.json()
    session_id = body.get("session_id")
    connect_token = body.get("connect_token")
    owner_id = body.get("owner_id")
    if not session_id or not connect_token:
        return JSONResponse({"error": "invalid_request"}, status_code=400)

    from cartesia_mcp.oauth_store import oauth_store

    try:
        pending = oauth_store.get_pending_session(session_id, connect_token)
    except KeyError:
        return JSONResponse({"error": "unknown_session"}, status_code=404)

    client = oauth_store.get_client(pending.client_id)
    payload: dict[str, Any] = {
        "client_id": pending.client_id,
        "client_name": client.client_name if client is not None else None,
        "redirect_uri": str(pending.params.redirect_uri),
    }
    if isinstance(owner_id, str) and owner_id:
        payload["has_stored_credential"] = oauth_store.has_client_credential(
            owner_id,
            pending.client_id,
        )
    return JSONResponse(payload)


def attach_hosted_routes(mcp: MCPServer) -> None:
    mcp._custom_starlette_routes.extend(
        [
            Route("/health", endpoint=health, methods=["GET"]),
            Route(
                "/.well-known/openai-apps-challenge",
                endpoint=openai_apps_challenge,
                methods=["GET"],
            ),
            Route("/icon.png", endpoint=icon_png, methods=["GET"]),
            Route("/favicon.ico", endpoint=icon_png, methods=["GET"]),
            Route("/icon.svg", endpoint=icon_svg, methods=["GET"]),
            Route("/apple-touch-icon.png", endpoint=icon_png, methods=["GET"]),
            Route("/", endpoint=index, methods=["GET"]),
            Route(
                "/internal/oauth/complete",
                endpoint=oauth_internal_complete,
                methods=["POST"],
            ),
            Route(
                "/internal/oauth/session",
                endpoint=oauth_internal_session,
                methods=["POST"],
            ),
        ]
    )


def claude_path_routes(mcp: MCPServer) -> list[Route]:
    """/mcp-claude on the same session manager, plus its own OAuth resource metadata."""
    handler = StreamableHTTPASGIApp(mcp.session_manager)
    auth = mcp.settings.auth
    if auth is None:
        return [Route(CLAUDE_MCP_PATH, endpoint=handler)]
    resource = AnyHttpUrl(f"{server_public_url()}{CLAUDE_MCP_PATH}")
    scopes = auth.required_scopes or []
    return [
        Route(
            CLAUDE_MCP_PATH,
            endpoint=RequireAuthMiddleware(
                handler, scopes, build_resource_metadata_url(resource)
            ),
        ),
        *create_protected_resource_routes(
            resource_url=resource,
            authorization_servers=[auth.issuer_url],
            scopes_supported=scopes,
        ),
    ]


class _JsonLineFormatter(logging.Formatter):
    """One JSON object per record, so each log reaches Datadog as a single event."""

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        try:
            fields = json.loads(message)
        except json.JSONDecodeError:
            fields = None
        if not isinstance(fields, dict):
            # Lead with the level for log parsers that read it from a plain-text message.
            fields = {"message": f"{record.levelname} {message}"}
        fields["level"] = record.levelname
        fields["logger.name"] = record.name
        if record.exc_info:
            fields["error.stack"] = self.formatException(record.exc_info)
        return json.dumps(fields)


def run_hosted(mcp: MCPServer) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(_JsonLineFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    if hosted_enabled():
        configure_hosted_oauth_store()
    attach_hosted_routes(mcp)

    import uvicorn

    from cartesia_mcp.mcp_rate_limit import McpRateLimitMiddleware
    from cartesia_mcp.mcp_request_log import McpRequestLogMiddleware
    from cartesia_mcp.mcp_stateless import StatelessMcpMiddleware
    from cartesia_mcp.oauth_request_log import OAuthRequestLogMiddleware
    from cartesia_mcp.origin_secret import OriginSecretMiddleware
    from cartesia_mcp.register_rate_limit import RegisterRateLimitMiddleware

    app = mcp.streamable_http_app(**hosted_streamable_http_kwargs())
    app.router.routes.extend(claude_path_routes(mcp))
    # Stateless: no sessions to cap or evict, so McpSessionCapMiddleware is not
    # installed. Watch initialize 429s and GET /mcp 405s for reconnect storms.
    app.add_middleware(StatelessMcpMiddleware)
    app.add_middleware(McpRateLimitMiddleware)
    app.add_middleware(McpRequestLogMiddleware)
    app.add_middleware(RegisterRateLimitMiddleware)
    # Outside the register limiter so its 429s are logged too.
    app.add_middleware(OAuthRequestLogMiddleware)
    app.add_middleware(OriginSecretMiddleware)
    uvicorn.run(
        app,
        host=hosted_bind_host(),
        port=hosted_bind_port(),
        log_level="info",
        log_config=None,
    )
