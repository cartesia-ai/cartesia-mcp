"""Tests for OAuth store authorization code exchange and refresh."""

import json

import pytest
from cryptography.fernet import Fernet
from mcp.server.auth.provider import AuthorizationParams
from mcp.shared.auth import OAuthClientInformationFull
from pydantic import AnyUrl

from cartesia_mcp.credential_cipher import CredentialCipher
from cartesia_mcp.oauth_provider import CartesiaOAuthProvider
from cartesia_mcp.oauth_store import (
    ACCESS_TOKEN_TTL_SECONDS,
    CLIENT_TTL_SECONDS,
    MemoryBackend,
    configure_oauth_store_from_env,
    oauth_store,
)


def _reset_store() -> None:
    oauth_store.use_backend(MemoryBackend())
    oauth_store.clear()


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
        state="state123",
        scopes=["mcp"],
        code_challenge="challenge",
        redirect_uri=AnyUrl("cursor://callback"),
        redirect_uri_provided_explicitly=True,
        resource=None,
    )


def test_oauth_code_exchange_roundtrip():
    _reset_store()

    client = _client()
    oauth_store.register_client(client)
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
    )
    pending = oauth_store.pop_pending(session_id)

    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    redirect = provider.build_resume_redirect(session_id, pending)
    assert "code=" in redirect
    assert "state=state123" in redirect

    auth_code_value = redirect.split("code=")[1].split("&")[0]
    auth_code = oauth_store.load_authorization_code(client, auth_code_value)
    assert auth_code is not None

    token = oauth_store.exchange_authorization_code(client, auth_code)
    assert token.access_token
    assert token.refresh_token
    assert token.expires_in == ACCESS_TOKEN_TTL_SECONDS

    loaded = oauth_store.resolve_mcp_access_token(token.access_token)
    assert loaded is not None
    assert loaded.cartesia_credential == "sk_car_oauth_test_key"
    assert loaded.cartesia_admin_credential is None


def test_oauth_admin_credential_propagates_to_access_token():
    _reset_store()

    client = _client()
    oauth_store.register_client(client)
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

    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    redirect = provider.build_resume_redirect(session_id, pending)
    auth_code_value = redirect.split("code=")[1].split("&")[0]
    auth_code = oauth_store.load_authorization_code(client, auth_code_value)
    assert auth_code is not None

    token = oauth_store.exchange_authorization_code(client, auth_code)
    loaded = oauth_store.resolve_mcp_access_token(token.access_token)
    assert loaded is not None
    assert loaded.cartesia_admin_credential == "sk_car_admin_test.key"

    refresh = oauth_store.load_refresh_token(client, token.refresh_token or "")
    assert refresh is not None
    rotated = oauth_store.exchange_refresh_token(client, refresh, scopes=["mcp"])
    loaded_after = oauth_store.resolve_mcp_access_token(rotated.access_token)
    assert loaded_after is not None
    assert loaded_after.cartesia_admin_credential == "sk_car_admin_test.key"


def test_refresh_token_rotation_revokes_previous_tokens():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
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
    )
    pending = oauth_store.pop_pending(session_id)
    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    redirect = provider.build_resume_redirect(session_id, pending)
    auth_code_value = redirect.split("code=")[1].split("&")[0]
    auth_code = oauth_store.load_authorization_code(client, auth_code_value)
    assert auth_code is not None
    first = oauth_store.exchange_authorization_code(client, auth_code)

    refresh = oauth_store.load_refresh_token(client, first.refresh_token or "")
    assert refresh is not None
    second = oauth_store.exchange_refresh_token(client, refresh, scopes=[])

    assert second.access_token != first.access_token
    assert second.refresh_token != first.refresh_token
    assert oauth_store.resolve_mcp_access_token(first.access_token) is None
    assert oauth_store.load_refresh_token(client, first.refresh_token or "") is None
    assert oauth_store.resolve_mcp_access_token(second.access_token) is not None


def test_connect_token_required():
    _reset_store()
    client = _client()
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        _params(),
    )

    with pytest.raises(KeyError):
        oauth_store.attach_credential(
            session_id,
            "wrong-token",
            "sk_car_oauth_test_key",
            completing_owner_id="org_test",
            completing_user_id="user_test",
        )

    oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
    )

    with pytest.raises(ValueError, match="already completed"):
        oauth_store.attach_credential(
            session_id,
            connect_token,
            "sk_car_other_test_key",
            completing_owner_id="org_test",
            completing_user_id="user_test",
        )


def test_attach_credential_is_idempotent_for_same_payload():
    _reset_store()
    client = _client()
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        _params(),
    )

    first = oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
        cartesia_admin_credential="sk_car_admin_test.key",
    )
    second = oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
        cartesia_admin_credential="sk_car_admin_test.key",
    )
    assert second.cartesia_credential == first.cartesia_credential
    assert second.cartesia_admin_credential == first.cartesia_admin_credential
    assert second.completing_owner_id == first.completing_owner_id


def test_attach_credential_allows_admin_upgrade_on_retry():
    _reset_store()
    client = _client()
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
    )
    updated = oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
        cartesia_admin_credential="sk_car_admin_test.key",
    )
    assert updated.cartesia_admin_credential == "sk_car_admin_test.key"


def test_completed_session_retries_issue_fresh_code():
    _reset_store()
    client = _client()
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        _params(),
    )
    pending = oauth_store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
    )
    oauth_store.remember_completed_session(
        session_id,
        connect_token,
        "org_test",
        "user_test",
        pending,
    )

    provider = CartesiaOAuthProvider(
        playground_url="https://play.cartesia.ai",
        mcp_server_url="https://mcp.cartesia.ai",
    )
    first = provider.build_resume_redirect(session_id, pending)
    second = provider.build_resume_redirect(
        session_id,
        oauth_store.get_completed_session(
            session_id,
            connect_token,
            "org_test",
            "user_test",
        ),
    )
    assert first != second
    assert "code=" in second


def test_authorization_code_is_single_use():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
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
    first = oauth_store.exchange_authorization_code(client, auth_code)
    assert first.access_token
    with pytest.raises(ValueError, match="Authorization code not found"):
        oauth_store.exchange_authorization_code(client, auth_code)


def test_refresh_token_is_single_use():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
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
    first = oauth_store.exchange_authorization_code(client, auth_code)
    refresh = oauth_store.load_refresh_token(client, first.refresh_token or "")
    assert refresh is not None
    second = oauth_store.exchange_refresh_token(client, refresh, scopes=[])
    assert second.access_token
    with pytest.raises(ValueError, match="Refresh token not found"):
        oauth_store.exchange_refresh_token(client, refresh, scopes=[])


def test_configure_hosted_requires_redis_url():
    _reset_store()
    with pytest.raises(RuntimeError, match="REDIS_URL is required"):
        configure_oauth_store_from_env(
            hosted=True,
            redis_url=None,
            encryption_keys=Fernet.generate_key().decode(),
        )


def test_configure_hosted_requires_encryption_keys():
    _reset_store()
    with pytest.raises(
        RuntimeError, match="MCP_CREDENTIAL_ENCRYPTION_KEYS is required"
    ):
        configure_oauth_store_from_env(
            hosted=True,
            redis_url="redis://localhost:6379/0",
            encryption_keys=" , ",
        )


def test_register_client_sets_ttl_and_get_refreshes():
    backend = MemoryBackend()
    oauth_store.use_backend(backend)
    oauth_store.clear()

    client = _client()
    oauth_store.register_client(client)
    key = f"mcp:oauth:client:{client.client_id}"
    _, expires_at = backend._data[key]
    assert expires_at is not None
    assert expires_at > __import__("time").time() + CLIENT_TTL_SECONDS - 5

    # Simulate an older expiry, then load to refresh.
    value, _ = backend._data[key]
    backend._data[key] = (value, __import__("time").time() + 60)
    loaded = oauth_store.get_client(client.client_id)
    assert loaded is not None
    _, refreshed_expires_at = backend._data[key]
    assert refreshed_expires_at is not None
    assert refreshed_expires_at > __import__("time").time() + CLIENT_TTL_SECONDS - 5


class _FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    def ping(self) -> bool:
        return True

    def get(self, key: str) -> str | None:
        return self.data.get(key)

    def getdel(self, key: str) -> str | None:
        self.ttls.pop(key, None)
        return self.data.pop(key, None)

    def set(
        self,
        key: str,
        value: str,
        *,
        xx: bool = False,
        keepttl: bool = False,
    ) -> bool | None:
        if xx and key not in self.data:
            return None
        self.data[key] = value
        if not keepttl:
            self.ttls.pop(key, None)
        return True

    def setex(self, key: str, ttl: int, value: str) -> None:
        self.data[key] = value
        self.ttls[key] = ttl

    def expire(self, key: str, ttl: int) -> bool:
        return key in self.data

    def delete(self, key: str) -> None:
        self.data.pop(key, None)
        self.ttls.pop(key, None)

    def scan_iter(self, match: str):
        prefix = match.removesuffix("*")
        return [key for key in list(self.data) if key.startswith(prefix)]


def _redis_backend(monkeypatch, fake: _FakeRedis, cipher: CredentialCipher):
    from cartesia_mcp.oauth_store import RedisBackend

    class _FakeRedisModule:
        @staticmethod
        def from_url(*_args, **_kwargs):
            return fake

    monkeypatch.setitem(__import__("sys").modules, "redis", _FakeRedisModule)
    return RedisBackend("redis://localhost:6379/0", cipher)


def test_redis_backend_json_roundtrip(monkeypatch):
    """RedisBackend must survive JSON encode/decode of OAuth payloads."""
    from cartesia_mcp.oauth_store import OAuthStore

    fake = _FakeRedis()
    cipher = CredentialCipher([Fernet.generate_key().decode()])
    store = OAuthStore(_redis_backend(monkeypatch, fake, cipher))
    client = _client()
    store.register_client(client)
    loaded_client = store.get_client(client.client_id)
    assert loaded_client is not None
    assert loaded_client.client_id == client.client_id

    session_id, connect_token = store.create_pending_session(
        client.client_id,
        _params(),
    )
    store.attach_credential(
        session_id,
        connect_token,
        "sk_car_oauth_test_key",
        completing_owner_id="org_test",
        completing_user_id="user_test",
        cartesia_admin_credential="sk_car_admin_test.key",
    )
    pending = store.pop_pending(session_id)
    auth_code = store.issue_authorization_code(
        client_id=pending.client_id,
        params=pending.params,
        cartesia_credential=pending.cartesia_credential or "",
        cartesia_admin_credential=pending.cartesia_admin_credential,
        completing_owner_id=pending.completing_owner_id,
        completing_user_id=pending.completing_user_id,
    )
    loaded_code = store.load_authorization_code(client, auth_code.code)
    assert loaded_code is not None
    token = store.exchange_authorization_code(client, loaded_code)
    assert token.refresh_token
    resolved = store.resolve_mcp_access_token(token.access_token)
    assert resolved is not None
    assert resolved.cartesia_credential == "sk_car_oauth_test_key"
    assert resolved.cartesia_admin_credential == "sk_car_admin_test.key"
    assert resolved.owner_id == "org_test"
    assert resolved.user_id == "user_test"

    with pytest.raises(ValueError, match="Authorization code not found"):
        store.exchange_authorization_code(client, loaded_code)

    stored = "".join(fake.data.values())
    assert "sk_car_oauth_test_key" not in stored
    assert "sk_car_admin_test.key" not in stored


def test_redis_backend_encrypts_existing_plaintext_entries(monkeypatch):
    fake = _FakeRedis()
    key = "mcp:oauth:access:legacy"
    fake.data[key] = json.dumps(
        {
            "token": "legacy",
            "cartesia_credential": "sk_car_legacy_key",
            "client_id": "test-client",
            "scopes": ["mcp"],
            "expires_at": 4102444800,
        }
    )
    fake.ttls[key] = 3600
    backend = _redis_backend(
        monkeypatch, fake, CredentialCipher([Fernet.generate_key().decode()])
    )

    assert backend.encrypt_stored_credentials() == 1
    assert backend.encrypt_stored_credentials() == 0

    assert "sk_car_legacy_key" not in fake.data[key]
    assert fake.ttls[key] == 3600
    loaded = backend.get_json(key)
    assert loaded is not None
    assert loaded["cartesia_credential"] == "sk_car_legacy_key"


def test_redis_backend_decrypts_with_rotated_keys_only(monkeypatch):
    fake = _FakeRedis()
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()
    _redis_backend(monkeypatch, fake, CredentialCipher([old_key])).set_json(
        "mcp:oauth:client-cred:x", {"cartesia_credential": "sk_car_rotating_key"}
    )

    rotated = _redis_backend(monkeypatch, fake, CredentialCipher([new_key, old_key]))
    loaded = rotated.get_json("mcp:oauth:client-cred:x")
    assert loaded is not None
    assert loaded["cartesia_credential"] == "sk_car_rotating_key"

    unrelated = _redis_backend(monkeypatch, fake, CredentialCipher([new_key]))
    assert unrelated.get_json("mcp:oauth:client-cred:x") is None


def test_revoke_token_removes_access_and_refresh():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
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
    oauth_store.revoke_token(token.access_token)
    assert oauth_store.resolve_mcp_access_token(token.access_token) is None
    assert oauth_store.load_refresh_token(client, token.refresh_token or "") is None


def test_resume_redirect_persists_owner_on_access_token():
    _reset_store()
    client = _client()
    oauth_store.register_client(client)
    session_id, connect_token = oauth_store.create_pending_session(
        client.client_id,
        _params(),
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
    resolved = oauth_store.resolve_mcp_access_token(token.access_token)
    assert resolved is not None
    assert resolved.owner_id == "org_logged"
    assert resolved.user_id == "user_logged"
    refreshed = oauth_store.exchange_refresh_token(
        client,
        oauth_store.load_refresh_token(client, token.refresh_token or ""),
        ["mcp"],
    )
    resolved_refresh = oauth_store.resolve_mcp_access_token(refreshed.access_token)
    assert resolved_refresh is not None
    assert resolved_refresh.owner_id == "org_logged"
    assert resolved_refresh.user_id == "user_logged"
