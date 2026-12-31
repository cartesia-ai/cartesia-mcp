"""Tests for OAuth provider token loading and refresh."""

import asyncio

import pytest
from mcp.server.auth.provider import (
    AuthorizationParams,
    AuthorizeError,
    RegistrationError,
)
from mcp.shared.auth import OAuthClientInformationFull
from pydantic import AnyUrl

from cartesia_mcp.oauth_provider import (
    CartesiaOAuthProvider,
    _redirect_uri_is_allowed,
)
from cartesia_mcp.oauth_store import MemoryBackend, oauth_store


def _reset_store() -> None:
    oauth_store.use_backend(MemoryBackend())
    oauth_store.clear()


@pytest.mark.parametrize(
    ("uri", "allowed"),
    [
        ("cursor://anysphere.cursor-mcp/oauth/callback", True),
        ("vscode://vscode.github-authentication/oauth/callback", True),
        ("vscode-insiders://callback", True),
        ("windsurf://oauth/callback", True),
        ("http://127.0.0.1:58135/callback", True),
        ("http://localhost:3118/callback", True),
        ("http://localhost:8787/callback", True),
        ("http://[::1]:8080/callback", True),
        ("https://claude.ai/api/mcp/auth_callback", True),
        ("https://claude.com/api/mcp/auth_callback", True),
        ("https://chatgpt.com/connector_platform_oauth_redirect", True),
        ("https://chatgpt.com/connector/oauth/abc123", True),
        ("https://www.cursor.com/agents/mcp/oauth/callback", True),
        ("https://cursor.com/agents/mcp/oauth/callback", True),
        ("https://vscode.dev/redirect", True),
        ("https://insiders.vscode.dev/redirect", True),
        ("https://api.devin.ai/mcp/oauth/callback", True),
        ("https://api.viktor.com/api/mcp/callback", True),
        ("https://api.truto.one/connect/cartesiamcp/callback", True),
        ("https://app.kylon.io/api/auth/callback/remote-mcp", True),
        ("https://dev.purework.ai/api/auth/callback/remote-mcp", True),
        ("https://app.lightsage.com/integrations/callback/mcp", True),
        ("https://auth.elaichi.ai/connect/cartesia-mcp/callback", True),
        ("https://grok.com/connectors-oauth-exchange-code/", True),
        ("https://console.x.ai/connectors-oauth-exchange-code/", True),
        ("https://agent.meta.ai/api/hatch/oauth/callback", True),
        ("https://muse.ai/api/hatch/oauth/callback", True),
        ("https://manus.im/api/webhook/mcp/callback", True),
        ("https://app.lobehub.com/oauth/connector/callback", True),
        ("https://openbot.run/mcp-sign-in/web", True),
        ("https://openbot.run/mcp-sign-in/app", True),
        ("https://antigravity.google/oauth-callback", True),
        ("https://antigravity.google.com/oauth/callback", True),
        (
            "https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-abc",
            True,
        ),
        ("https://oauth-redirect.googleusercontent.com/a/app-callback", True),
        (
            "https://oauth-redirect-sandbox.googleusercontent.com/r/user_bound_custom-mcp-x",
            True,
        ),
        ("https://oauth-redirect-test.googleusercontent.com/a/test", True),
        ("https://vertexaisearch.cloud.google.com/oauth-redirect", True),
        ("https://www.make.com/oauth/cb/mcp", True),
        ("https://oauth.n8n.cloud/oauth2/callback", True),
        ("https://replit.com/connectors/oauth/callback", True),
        ("https://identity.snowflake.com/oauth2/callback", True),
        (
            "https://oauth-callbacks.cloudflareaccess.com/cdn-cgi/access/outbound-oauth-callback",
            True,
        ),
        ("zed://oauth/callback", True),
        ("raycast://extensions/oauth/callback", True),
        ("https://evil.attacker.com/steal", False),
        ("https://api.devin.ai/other", False),
        ("https://app.kylon.io/api/auth/callback/remote-mcp/extra", False),
        ("https://dev.purework.ai/other", False),
        ("https://other.kylon.io/api/auth/callback/remote-mcp", False),
        ("http://app.kylon.io/api/auth/callback/remote-mcp", False),
        ("https://grok.com/connectors-oauth-exchange-code", False),
        ("https://grok.com/other", False),
        ("https://console.x.ai/other", False),
        ("https://agent.meta.ai/other", False),
        ("https://muse.ai/other", False),
        ("https://manus.im/other", False),
        ("https://app.lobehub.com/other", False),
        ("https://openbot.run/other", False),
        ("https://oauth-callbacks.cloudflareaccess.com/other", False),
        (
            "https://dash.cloudflare.com/abc123/one/access-controls/ai-controls/mcp-server/oauth-callback/x",
            False,
        ),
        ("https://oauth-redirect.googleusercontent.com/other", False),
        ("https://vertexaisearch.cloud.google.com/other", False),
        ("https://make.com/oauth/cb/mcp", False),
        ("https://www.make.com/oauth/cb/other", False),
        ("https://example.com/callback", False),
        ("https://claude.ai/evil", False),
        ("https://chatgpt.com/other", False),
        ("https://www.cursor.com/evil", False),
        ("javascript:alert(1)", False),
        ("data:text/html,hi", False),
        ("file:///etc/passwd", False),
        ("vbscript:msgbox", False),
        ("blob:https://evil.example/x", False),
        ("about:blank", False),
        ("http://evil.com/callback", False),
        ("http://evil.localhost/callback", False),
        ("https://user:pass@claude.ai/api/mcp/auth_callback", False),
        ("cursor:", False),
    ],
)
def test_redirect_uri_allowlist(uri: str, allowed: bool):
    assert _redirect_uri_is_allowed(uri) is allowed


def test_extra_https_redirects_from_env(monkeypatch):
    monkeypatch.setenv(
        "MCP_OAUTH_EXTRA_HTTPS_REDIRECTS",
        "partner.example|/mcp/oauth/callback, bad-entry, missingpath|",
    )
    assert (
        _redirect_uri_is_allowed("https://partner.example/mcp/oauth/callback") is True
    )
    assert _redirect_uri_is_allowed("https://partner.example/other") is False
    monkeypatch.delenv("MCP_OAUTH_EXTRA_HTTPS_REDIRECTS", raising=False)
    assert (
        _redirect_uri_is_allowed("https://partner.example/mcp/oauth/callback") is False
    )


def test_register_client_accepts_kylon_redirects():
    _reset_store()
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    client = OAuthClientInformationFull(
        client_id="kylon-client",
        client_secret=None,
        redirect_uris=[
            AnyUrl("https://app.kylon.io/api/auth/callback/remote-mcp"),
            AnyUrl("https://dev.purework.ai/api/auth/callback/remote-mcp"),
        ],
        client_name="Kylon",
        grant_types=["authorization_code", "refresh_token"],
        token_endpoint_auth_method="none",
    )
    asyncio.run(provider.register_client(client))
    assert asyncio.run(provider.get_client(client.client_id)) == client


def test_register_client_rejects_arbitrary_https_redirect():
    _reset_store()
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    rejected = "https://evil.attacker.com/steal"
    client = OAuthClientInformationFull(
        client_id="evil-client",
        client_secret=None,
        redirect_uris=[AnyUrl(rejected)],
        client_name="Evil",
        token_endpoint_auth_method="none",
    )
    with pytest.raises(RegistrationError) as exc_info:
        asyncio.run(provider.register_client(client))
    assert exc_info.value.error == "invalid_redirect_uri"
    assert rejected in (exc_info.value.error_description or "")
    assert "MCP_OAUTH_EXTRA_HTTPS_REDIRECTS" in (exc_info.value.error_description or "")
    assert "Bearer" in (exc_info.value.error_description or "")
    assert "issues/new" in (exc_info.value.error_description or "")


def test_authorize_rejects_disallowed_redirect_with_authorize_error():
    _reset_store()
    client = _client()
    # Client registered before allowlisting; authorize must still reject cleanly.
    rejected = "https://evil.attacker.com/steal"
    client.redirect_uris = [AnyUrl(rejected)]
    oauth_store.register_client(client)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    with pytest.raises(AuthorizeError) as exc_info:
        asyncio.run(
            provider.authorize(
                client,
                AuthorizationParams(
                    state="s",
                    scopes=["mcp"],
                    code_challenge="challenge",
                    redirect_uri=AnyUrl(rejected),
                    redirect_uri_provided_explicitly=True,
                    resource=None,
                ),
            )
        )
    assert exc_info.value.error == "invalid_request"
    assert rejected in (exc_info.value.error_description or "")


def test_build_resume_redirect_rejects_disallowed_uri():
    _reset_store()
    client = _client()
    # Simulate a client registered before the allowlist existed.
    rejected = "https://evil.attacker.com/steal"
    client.redirect_uris = [AnyUrl(rejected)]
    oauth_store.register_client(client)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        AuthorizationParams(
            state="s",
            scopes=["mcp"],
            code_challenge="challenge",
            redirect_uri=AnyUrl(rejected),
            redirect_uri_provided_explicitly=True,
            resource=None,
        ),
    )
    oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
    )
    pending = oauth_store.pop_pending(session_id)
    with pytest.raises(ValueError, match="redirect_uri is not allowed"):
        provider.build_resume_redirect(session_id, pending)


def _client() -> OAuthClientInformationFull:
    return OAuthClientInformationFull(
        client_id="test-client",
        client_secret=None,
        redirect_uris=[AnyUrl("cursor://callback")],
        client_name="Test",
        token_endpoint_auth_method="none",
    )


def _params() -> AuthorizationParams:
    return AuthorizationParams(
        state="s",
        scopes=["mcp"],
        code_challenge="challenge",
        redirect_uri=AnyUrl("cursor://callback"),
        redirect_uri_provided_explicitly=True,
        resource=None,
    )


def _issue_tokens(provider: CartesiaOAuthProvider, client: OAuthClientInformationFull):
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        _params(),
    )
    oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
        cartesia_admin_credential="sk_car_admin_test.key",
    )
    pending = oauth_store.pop_pending(session_id)
    redirect = provider.build_resume_redirect(session_id, pending)
    auth_code = asyncio.run(
        provider.load_authorization_code(
            client,
            redirect.split("code=")[1].split("&")[0],
        )
    )
    assert auth_code is not None
    return asyncio.run(provider.exchange_authorization_code(client, auth_code))


def test_mcp_oauth_access_token_resolves_stored_credential():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    token = _issue_tokens(provider, client)
    access = asyncio.run(provider.load_access_token(token.access_token))

    assert access is not None
    assert access.token == "sk_car_oauth_test_key"
    assert access.client_id == "test-client"


def test_provider_refresh_grant_rotates_tokens():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    first = _issue_tokens(provider, client)
    assert first.refresh_token

    refresh = asyncio.run(provider.load_refresh_token(client, first.refresh_token))
    assert refresh is not None
    second = asyncio.run(
        provider.exchange_refresh_token(client, refresh, scopes=["mcp"])
    )
    assert second.access_token != first.access_token
    assert second.refresh_token != first.refresh_token

    access = asyncio.run(provider.load_access_token(second.access_token))
    assert access is not None
    assert access.token == "sk_car_oauth_test_key"


def test_provider_revoke_uses_opaque_mcp_bearer():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    issued = _issue_tokens(provider, client)
    access = asyncio.run(provider.load_access_token(issued.access_token))
    assert access is not None
    assert access.token == "sk_car_oauth_test_key"
    assert (access.claims or {}).get("mcp_access_token") == issued.access_token

    asyncio.run(provider.revoke_token(access))
    assert oauth_store.resolve_mcp_access_token(issued.access_token) is None
    assert oauth_store.load_refresh_token(client, issued.refresh_token or "") is None
