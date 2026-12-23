"""OAuth state for hosted MCP (in-memory for tests; Redis required when hosted)."""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from cryptography.fernet import InvalidToken
from mcp.server.auth.provider import (
    AuthorizationCode,
    AuthorizationParams,
    RefreshToken,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyUrl

from cartesia_mcp.credential_cipher import CredentialCipher, is_encrypted

logger = logging.getLogger(__name__)

AUTH_CODE_TTL_SECONDS = 600
PENDING_SESSION_TTL_SECONDS = 600
COMPLETED_SESSION_TTL_SECONDS = 600
ACCESS_TOKEN_TTL_SECONDS = 24 * 60 * 60
REFRESH_TOKEN_TTL_SECONDS = 30 * 24 * 60 * 60
# Idle DCR clients expire; authorize/token refresh extends the TTL.
CLIENT_TTL_SECONDS = 90 * 24 * 60 * 60
# Reconnects reuse this copy. Each successful connect refreshes the TTL.
CLIENT_CREDENTIAL_TTL_SECONDS = CLIENT_TTL_SECONDS

_KEY_CLIENT = "mcp:oauth:client:"
_KEY_PENDING = "mcp:oauth:pending:"
_KEY_COMPLETED = "mcp:oauth:completed:"
_KEY_AUTH_CODE = "mcp:oauth:code:"
_KEY_CODE_CREDENTIALS = "mcp:oauth:code-cred:"
_KEY_ACCESS = "mcp:oauth:access:"
_KEY_REFRESH = "mcp:oauth:refresh:"
_KEY_REGISTER_RL = "mcp:oauth:register-rl:"
_KEY_MCP_RL = "mcp:http:rl:"
_KEY_CLIENT_CREDENTIAL = "mcp:oauth:client-cred:"
_KEY_HOST_CLIENT = "mcp:host-client:"
_KEY_ACTIVITY = "mcp:activity:"
# Last initialize clientInfo for a credential. Refreshed on read.
HOST_CLIENT_TTL_SECONDS = ACCESS_TOKEN_TTL_SECONDS

# Top-level fields of a stored entry that hold a Cartesia API key.
_CREDENTIAL_FIELDS = ("cartesia_credential", "cartesia_admin_credential")
_CREDENTIAL_KEY_PREFIXES = (
    _KEY_PENDING,
    _KEY_COMPLETED,
    _KEY_CODE_CREDENTIALS,
    _KEY_ACCESS,
    _KEY_REFRESH,
    _KEY_CLIENT_CREDENTIAL,
)


@dataclass
class PendingConnectSession:
    client_id: str
    params: AuthorizationParams
    connect_token: str
    cartesia_credential: str | None = None
    cartesia_admin_credential: str | None = None
    completing_owner_id: str | None = None
    completing_user_id: str | None = None
    created_at: float = field(default_factory=time.time)


@dataclass
class StoredMcpAccessToken:
    token: str
    cartesia_credential: str
    client_id: str
    scopes: list[str]
    expires_at: int
    cartesia_admin_credential: str | None = None
    refresh_token: str | None = None
    owner_id: str | None = None
    user_id: str | None = None


@dataclass
class StoredMcpRefreshToken:
    token: str
    cartesia_credential: str
    client_id: str
    scopes: list[str]
    expires_at: int
    cartesia_admin_credential: str | None = None
    access_token: str | None = None
    owner_id: str | None = None
    user_id: str | None = None


class StoreBackend(Protocol):
    def get_json(self, key: str) -> dict[str, Any] | None: ...

    def pop_json(self, key: str) -> dict[str, Any] | None: ...

    def set_json(
        self,
        key: str,
        value: dict[str, Any],
        *,
        ttl_seconds: int | None = None,
    ) -> None: ...

    def expire(self, key: str, ttl_seconds: int) -> None: ...

    def incr(self, key: str, *, ttl_seconds: int) -> int: ...

    def delete(self, key: str) -> None: ...

    def clear(self) -> None: ...


class MemoryBackend:
    def __init__(self) -> None:
        self._data: dict[str, tuple[dict[str, Any], float | None]] = {}
        self._counters: dict[str, tuple[int, float | None]] = {}

    def get_json(self, key: str) -> dict[str, Any] | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and expires_at < time.time():
            self._data.pop(key, None)
            return None
        return value

    def pop_json(self, key: str) -> dict[str, Any] | None:
        entry = self._data.pop(key, None)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and expires_at < time.time():
            return None
        return value

    def set_json(
        self,
        key: str,
        value: dict[str, Any],
        *,
        ttl_seconds: int | None = None,
    ) -> None:
        expires_at = time.time() + ttl_seconds if ttl_seconds is not None else None
        self._data[key] = (value, expires_at)

    def expire(self, key: str, ttl_seconds: int) -> None:
        entry = self._data.get(key)
        if entry is None:
            return
        value, _ = entry
        self._data[key] = (value, time.time() + ttl_seconds)

    def incr(self, key: str, *, ttl_seconds: int) -> int:
        now = time.time()
        entry = self._counters.get(key)
        if entry is not None:
            count, expires_at = entry
            if expires_at is not None and expires_at < now:
                entry = None
        if entry is None:
            self._counters[key] = (1, now + ttl_seconds)
            return 1
        count, expires_at = entry
        count += 1
        self._counters[key] = (count, expires_at)
        return count

    def delete(self, key: str) -> None:
        self._data.pop(key, None)
        self._counters.pop(key, None)

    def clear(self) -> None:
        self._data.clear()
        self._counters.clear()


class RedisBackend:
    """Redis storage that keeps Cartesia credentials encrypted at rest."""

    def __init__(self, redis_url: str, cipher: CredentialCipher) -> None:
        import redis

        self._redis = redis.from_url(redis_url, decode_responses=True)
        self._redis.ping()
        self._cipher = cipher

    def _seal(self, value: dict[str, Any]) -> dict[str, Any]:
        sealed = dict(value)
        for name in _CREDENTIAL_FIELDS:
            item = sealed.get(name)
            if isinstance(item, str) and item and not is_encrypted(item):
                sealed[name] = self._cipher.encrypt(item)
        return sealed

    def _open(self, raw: str | bytes) -> dict[str, Any] | None:
        value = json.loads(raw)
        try:
            for name in _CREDENTIAL_FIELDS:
                item = value.get(name)
                if isinstance(item, str):
                    value[name] = self._cipher.decrypt(item)
        except InvalidToken:
            logger.warning("Ignoring a stored OAuth entry no configured key decrypts")
            return None
        return value

    def get_json(self, key: str) -> dict[str, Any] | None:
        raw = self._redis.get(key)
        if raw is None:
            return None
        return self._open(raw)

    def pop_json(self, key: str) -> dict[str, Any] | None:
        # GETDEL is atomic — only one redeeming request can win.
        raw = self._redis.getdel(key)
        if raw is None:
            return None
        return self._open(raw)

    def set_json(
        self,
        key: str,
        value: dict[str, Any],
        *,
        ttl_seconds: int | None = None,
    ) -> None:
        payload = json.dumps(self._seal(value))
        if ttl_seconds is None:
            self._redis.set(key, payload)
        else:
            self._redis.setex(key, ttl_seconds, payload)

    def encrypt_stored_credentials(self) -> int:
        """Encrypt credentials stored before encryption was enabled; returns the count.

        XX keeps an entry that was consumed or expired in the meantime from
        reappearing, and KEEPTTL leaves its expiry unchanged.
        """
        rewritten = 0
        for prefix in _CREDENTIAL_KEY_PREFIXES:
            for key in self._redis.scan_iter(match=f"{prefix}*"):
                raw = self._redis.get(key)
                if raw is None:
                    continue
                value = json.loads(raw)
                sealed = self._seal(value)
                if sealed != value and self._redis.set(
                    key, json.dumps(sealed), xx=True, keepttl=True
                ):
                    rewritten += 1
        return rewritten

    def expire(self, key: str, ttl_seconds: int) -> None:
        self._redis.expire(key, ttl_seconds)

    def incr(self, key: str, *, ttl_seconds: int) -> int:
        count = int(self._redis.incr(key))
        if count == 1:
            self._redis.expire(key, ttl_seconds)
        return count

    def delete(self, key: str) -> None:
        self._redis.delete(key)

    def clear(self) -> None:
        raise RuntimeError("RedisBackend.clear() is not supported in production")


def _params_to_dict(params: AuthorizationParams) -> dict[str, Any]:
    return {
        "state": params.state,
        "scopes": list(params.scopes or []),
        "code_challenge": params.code_challenge,
        "redirect_uri": str(params.redirect_uri),
        "redirect_uri_provided_explicitly": params.redirect_uri_provided_explicitly,
        "resource": params.resource,
    }


def _params_from_dict(data: dict[str, Any]) -> AuthorizationParams:
    return AuthorizationParams(
        state=data.get("state"),
        scopes=data.get("scopes"),
        code_challenge=data["code_challenge"],
        redirect_uri=AnyUrl(data["redirect_uri"]),
        redirect_uri_provided_explicitly=data["redirect_uri_provided_explicitly"],
        resource=data.get("resource"),
    )


def _pending_to_dict(pending: PendingConnectSession) -> dict[str, Any]:
    return {
        "client_id": pending.client_id,
        "params": _params_to_dict(pending.params),
        "connect_token": pending.connect_token,
        "cartesia_credential": pending.cartesia_credential,
        "cartesia_admin_credential": pending.cartesia_admin_credential,
        "completing_owner_id": pending.completing_owner_id,
        "completing_user_id": pending.completing_user_id,
        "created_at": pending.created_at,
    }


def _pending_from_dict(data: dict[str, Any]) -> PendingConnectSession:
    return PendingConnectSession(
        client_id=data["client_id"],
        params=_params_from_dict(data["params"]),
        connect_token=data["connect_token"],
        cartesia_credential=data.get("cartesia_credential"),
        cartesia_admin_credential=data.get("cartesia_admin_credential"),
        completing_owner_id=data.get("completing_owner_id"),
        completing_user_id=data.get("completing_user_id"),
        created_at=float(data.get("created_at") or time.time()),
    )


def _access_to_dict(stored: StoredMcpAccessToken) -> dict[str, Any]:
    return {
        "token": stored.token,
        "cartesia_credential": stored.cartesia_credential,
        "client_id": stored.client_id,
        "scopes": list(stored.scopes),
        "expires_at": stored.expires_at,
        "cartesia_admin_credential": stored.cartesia_admin_credential,
        "refresh_token": stored.refresh_token,
        "owner_id": stored.owner_id,
        "user_id": stored.user_id,
    }


def _access_from_dict(data: dict[str, Any]) -> StoredMcpAccessToken:
    return StoredMcpAccessToken(
        token=data["token"],
        cartesia_credential=data["cartesia_credential"],
        client_id=data["client_id"],
        scopes=list(data.get("scopes") or []),
        expires_at=int(data["expires_at"]),
        cartesia_admin_credential=data.get("cartesia_admin_credential"),
        refresh_token=data.get("refresh_token"),
        owner_id=data.get("owner_id"),
        user_id=data.get("user_id"),
    )


def _refresh_to_dict(stored: StoredMcpRefreshToken) -> dict[str, Any]:
    return {
        "token": stored.token,
        "cartesia_credential": stored.cartesia_credential,
        "client_id": stored.client_id,
        "scopes": list(stored.scopes),
        "expires_at": stored.expires_at,
        "cartesia_admin_credential": stored.cartesia_admin_credential,
        "access_token": stored.access_token,
        "owner_id": stored.owner_id,
        "user_id": stored.user_id,
    }


def _refresh_from_dict(data: dict[str, Any]) -> StoredMcpRefreshToken:
    return StoredMcpRefreshToken(
        token=data["token"],
        cartesia_credential=data["cartesia_credential"],
        client_id=data["client_id"],
        scopes=list(data.get("scopes") or []),
        expires_at=int(data["expires_at"]),
        cartesia_admin_credential=data.get("cartesia_admin_credential"),
        access_token=data.get("access_token"),
        owner_id=data.get("owner_id"),
        user_id=data.get("user_id"),
    )


def _auth_code_to_dict(auth_code: AuthorizationCode) -> dict[str, Any]:
    return {
        "code": auth_code.code,
        "scopes": list(auth_code.scopes),
        "expires_at": auth_code.expires_at,
        "client_id": auth_code.client_id,
        "code_challenge": auth_code.code_challenge,
        "redirect_uri": str(auth_code.redirect_uri),
        "redirect_uri_provided_explicitly": auth_code.redirect_uri_provided_explicitly,
        "resource": auth_code.resource,
        "subject": auth_code.subject,
    }


def _auth_code_from_dict(data: dict[str, Any]) -> AuthorizationCode:
    return AuthorizationCode(
        code=data["code"],
        scopes=list(data.get("scopes") or []),
        expires_at=float(data["expires_at"]),
        client_id=data["client_id"],
        code_challenge=data["code_challenge"],
        redirect_uri=AnyUrl(data["redirect_uri"]),
        redirect_uri_provided_explicitly=data["redirect_uri_provided_explicitly"],
        resource=data.get("resource"),
        subject=data.get("subject"),
    )


class OAuthStore:
    def __init__(self, backend: StoreBackend | None = None) -> None:
        self._backend: StoreBackend = backend or MemoryBackend()

    def use_backend(self, backend: StoreBackend) -> None:
        self._backend = backend

    def clear(self) -> None:
        self._backend.clear()

    def register_client(self, client: OAuthClientInformationFull) -> None:
        self._backend.set_json(
            f"{_KEY_CLIENT}{client.client_id}",
            client.model_dump(mode="json"),
            ttl_seconds=CLIENT_TTL_SECONDS,
        )

    def put_host_client(self, key: str, name: str, version: str | None) -> None:
        self._backend.set_json(
            f"{_KEY_HOST_CLIENT}{key}",
            {"name": name, "version": version},
            ttl_seconds=HOST_CLIENT_TTL_SECONDS,
        )

    def get_host_client(self, key: str) -> tuple[str, str | None] | None:
        redis_key = f"{_KEY_HOST_CLIENT}{key}"
        data = self._backend.get_json(redis_key)
        if not isinstance(data, dict):
            return None
        name = data.get("name")
        if not isinstance(name, str) or not name:
            return None
        self._backend.expire(redis_key, HOST_CLIENT_TTL_SECONDS)
        version = data.get("version")
        return name, version if isinstance(version, str) else None

    def delete_host_client(self, key: str) -> None:
        self._backend.delete(f"{_KEY_HOST_CLIENT}{key}")

    def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        key = f"{_KEY_CLIENT}{client_id}"
        data = self._backend.get_json(key)
        if data is None:
            return None
        # Refresh TTL on use so active clients are not evicted.
        self._backend.expire(key, CLIENT_TTL_SECONDS)
        return OAuthClientInformationFull.model_validate(data)

    def increment_register_attempts(
        self,
        client_ip: str,
        *,
        window_seconds: int,
    ) -> int:
        """Increment and return the /register attempt count for an IP window."""
        return self._backend.incr(
            f"{_KEY_REGISTER_RL}{client_ip}",
            ttl_seconds=window_seconds,
        )

    def increment_mcp_attempts(
        self,
        bucket: str,
        *,
        window_seconds: int,
    ) -> int:
        """Increment and return the /mcp attempt count for a rate-limit bucket."""
        return self._backend.incr(
            f"{_KEY_MCP_RL}{bucket}",
            ttl_seconds=window_seconds,
        )

    def mark_first(self, key: str, *, ttl_seconds: int) -> bool:
        """True the first time key is seen within ttl_seconds (activity counters)."""
        return self._backend.incr(f"{_KEY_ACTIVITY}{key}", ttl_seconds=ttl_seconds) == 1

    def release_first(self, key: str) -> None:
        """Forget a mark_first key so its next call counts as the first again."""
        self._backend.delete(f"{_KEY_ACTIVITY}{key}")

    def create_pending_session(
        self,
        client_id: str,
        params: AuthorizationParams,
    ) -> tuple[str, str]:
        session_id = secrets.token_urlsafe(32)
        connect_token = secrets.token_urlsafe(32)
        pending = PendingConnectSession(
            client_id=client_id,
            params=params,
            connect_token=connect_token,
        )
        self._backend.set_json(
            f"{_KEY_PENDING}{session_id}",
            _pending_to_dict(pending),
            ttl_seconds=PENDING_SESSION_TTL_SECONDS,
        )
        return session_id, connect_token

    def get_pending_session(
        self,
        session_id: str,
        connect_token: str,
    ) -> PendingConnectSession:
        data = self._backend.get_json(f"{_KEY_PENDING}{session_id}")
        if data is None:
            raise KeyError(f"Unknown MCP OAuth session: {session_id}")
        pending = _pending_from_dict(data)
        if not secrets.compare_digest(pending.connect_token, connect_token):
            raise KeyError(f"Unknown MCP OAuth session: {session_id}")
        return pending

    def _save_pending(self, session_id: str, pending: PendingConnectSession) -> None:
        self._backend.set_json(
            f"{_KEY_PENDING}{session_id}",
            _pending_to_dict(pending),
            ttl_seconds=PENDING_SESSION_TTL_SECONDS,
        )

    def attach_credential(
        self,
        session_id: str,
        connect_token: str,
        cartesia_credential: str,
        *,
        completing_owner_id: str,
        completing_user_id: str,
        cartesia_admin_credential: str | None = None,
    ) -> PendingConnectSession:
        pending = self.get_pending_session(session_id, connect_token)
        if pending.cartesia_credential is not None:
            if (
                pending.completing_owner_id == completing_owner_id
                and pending.completing_user_id == completing_user_id
                and pending.cartesia_credential == cartesia_credential
            ):
                if cartesia_admin_credential:
                    pending.cartesia_admin_credential = cartesia_admin_credential
                    self._save_pending(session_id, pending)
                return pending
            raise ValueError("MCP OAuth session already completed")
        if (
            pending.completing_owner_id is not None
            and pending.completing_owner_id != completing_owner_id
        ):
            raise ValueError("MCP OAuth session bound to a different organization")
        pending.completing_owner_id = completing_owner_id
        pending.completing_user_id = completing_user_id
        pending.cartesia_credential = cartesia_credential
        pending.cartesia_admin_credential = cartesia_admin_credential
        self._save_pending(session_id, pending)
        return pending

    def _client_credential_key(self, owner_id: str, client_id: str) -> str:
        digest = hashlib.sha256(f"{owner_id}\0{client_id}".encode()).hexdigest()
        return f"{_KEY_CLIENT_CREDENTIAL}{digest}"

    def remember_client_credential(
        self,
        owner_id: str,
        client_id: str,
        cartesia_credential: str,
    ) -> None:
        if not owner_id or not client_id or not cartesia_credential:
            return
        self._backend.set_json(
            self._client_credential_key(owner_id, client_id),
            {
                "owner_id": owner_id,
                "client_id": client_id,
                "cartesia_credential": cartesia_credential,
            },
            ttl_seconds=CLIENT_CREDENTIAL_TTL_SECONDS,
        )

    def get_client_credential(self, owner_id: str, client_id: str) -> str | None:
        data = self._backend.get_json(self._client_credential_key(owner_id, client_id))
        if not isinstance(data, dict):
            return None
        if data.get("owner_id") != owner_id or data.get("client_id") != client_id:
            return None
        credential = data.get("cartesia_credential")
        if not isinstance(credential, str) or not credential:
            return None
        return credential

    def has_client_credential(self, owner_id: str, client_id: str) -> bool:
        return self.get_client_credential(owner_id, client_id) is not None

    def forget_client_credential(self, owner_id: str, client_id: str) -> None:
        """Drop a remembered Cartesia bearer so the next reconnect mints a new key."""
        if not owner_id or not client_id:
            return
        self._backend.delete(self._client_credential_key(owner_id, client_id))

    def remember_completed_session(
        self,
        session_id: str,
        connect_token: str,
        completing_owner_id: str,
        completing_user_id: str,
        pending: PendingConnectSession,
    ) -> None:
        key = self._completed_redirect_key(
            session_id,
            connect_token,
            completing_owner_id,
            completing_user_id,
        )
        self._backend.set_json(
            f"{_KEY_COMPLETED}{key}",
            _pending_to_dict(pending),
            ttl_seconds=COMPLETED_SESSION_TTL_SECONDS,
        )

    def get_completed_session(
        self,
        session_id: str,
        connect_token: str,
        completing_owner_id: str,
        completing_user_id: str,
    ) -> PendingConnectSession | None:
        key = self._completed_redirect_key(
            session_id,
            connect_token,
            completing_owner_id,
            completing_user_id,
        )
        data = self._backend.get_json(f"{_KEY_COMPLETED}{key}")
        if data is None:
            return None
        return _pending_from_dict(data)

    def _completed_redirect_key(
        self,
        session_id: str,
        connect_token: str,
        completing_owner_id: str,
        completing_user_id: str,
    ) -> str:
        return (
            f"{session_id}:{connect_token}:{completing_owner_id}:{completing_user_id}"
        )

    def pop_pending(self, session_id: str) -> PendingConnectSession:
        data = self._backend.get_json(f"{_KEY_PENDING}{session_id}")
        if data is None:
            raise KeyError(f"Unknown MCP OAuth session: {session_id}")
        self._backend.delete(f"{_KEY_PENDING}{session_id}")
        return _pending_from_dict(data)

    def issue_authorization_code(
        self,
        *,
        client_id: str,
        params: AuthorizationParams,
        cartesia_credential: str,
        cartesia_admin_credential: str | None = None,
        completing_owner_id: str | None = None,
        completing_user_id: str | None = None,
    ) -> AuthorizationCode:
        code = secrets.token_urlsafe(32)
        auth_code = AuthorizationCode(
            code=code,
            scopes=list(params.scopes or []),
            expires_at=time.time() + AUTH_CODE_TTL_SECONDS,
            client_id=client_id,
            code_challenge=params.code_challenge,
            redirect_uri=params.redirect_uri,
            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
            resource=params.resource,
        )
        self._backend.set_json(
            f"{_KEY_AUTH_CODE}{code}",
            _auth_code_to_dict(auth_code),
            ttl_seconds=AUTH_CODE_TTL_SECONDS,
        )
        self._backend.set_json(
            f"{_KEY_CODE_CREDENTIALS}{code}",
            {
                "cartesia_credential": cartesia_credential,
                "cartesia_admin_credential": cartesia_admin_credential,
                "client_id": client_id,
                "scopes": list(params.scopes or []),
                "owner_id": completing_owner_id,
                "user_id": completing_user_id,
            },
            ttl_seconds=AUTH_CODE_TTL_SECONDS,
        )
        return auth_code

    def load_authorization_code(
        self,
        client: OAuthClientInformationFull,
        authorization_code: str,
    ) -> AuthorizationCode | None:
        data = self._backend.get_json(f"{_KEY_AUTH_CODE}{authorization_code}")
        if data is None:
            return None
        stored = _auth_code_from_dict(data)
        if stored.client_id != client.client_id:
            return None
        if stored.expires_at < time.time():
            return None
        return stored

    def _issue_token_pair(
        self,
        *,
        client_id: str,
        scopes: list[str],
        cartesia_credential: str,
        cartesia_admin_credential: str | None,
        owner_id: str | None = None,
        user_id: str | None = None,
    ) -> OAuthToken:
        access_token = secrets.token_urlsafe(32)
        refresh_token = secrets.token_urlsafe(32)
        now = int(time.time())
        access_expires_at = now + ACCESS_TOKEN_TTL_SECONDS
        refresh_expires_at = now + REFRESH_TOKEN_TTL_SECONDS

        access = StoredMcpAccessToken(
            token=access_token,
            cartesia_credential=cartesia_credential,
            client_id=client_id,
            scopes=scopes,
            expires_at=access_expires_at,
            cartesia_admin_credential=cartesia_admin_credential,
            refresh_token=refresh_token,
            owner_id=owner_id,
            user_id=user_id,
        )
        refresh = StoredMcpRefreshToken(
            token=refresh_token,
            cartesia_credential=cartesia_credential,
            client_id=client_id,
            scopes=scopes,
            expires_at=refresh_expires_at,
            cartesia_admin_credential=cartesia_admin_credential,
            access_token=access_token,
            owner_id=owner_id,
            user_id=user_id,
        )
        self._backend.set_json(
            f"{_KEY_ACCESS}{access_token}",
            _access_to_dict(access),
            ttl_seconds=ACCESS_TOKEN_TTL_SECONDS,
        )
        self._backend.set_json(
            f"{_KEY_REFRESH}{refresh_token}",
            _refresh_to_dict(refresh),
            ttl_seconds=REFRESH_TOKEN_TTL_SECONDS,
        )
        return OAuthToken(
            access_token=access_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_TTL_SECONDS,
            scope=" ".join(scopes) if scopes else None,
            refresh_token=refresh_token,
        )

    def exchange_authorization_code(
        self,
        client: OAuthClientInformationFull,
        authorization_code: AuthorizationCode,
    ) -> OAuthToken:
        # Atomic pop so concurrent exchanges cannot both mint token pairs.
        creds = self._backend.pop_json(
            f"{_KEY_CODE_CREDENTIALS}{authorization_code.code}"
        )
        self._backend.delete(f"{_KEY_AUTH_CODE}{authorization_code.code}")
        if creds is None:
            raise ValueError("Authorization code not found")
        if creds.get("client_id") != client.client_id:
            raise ValueError("Authorization code not found")

        return self._issue_token_pair(
            client_id=client.client_id,
            scopes=list(creds.get("scopes") or authorization_code.scopes or []),
            cartesia_credential=creds["cartesia_credential"],
            cartesia_admin_credential=creds.get("cartesia_admin_credential"),
            owner_id=creds.get("owner_id"),
            user_id=creds.get("user_id"),
        )

    def resolve_mcp_access_token(self, token: str) -> StoredMcpAccessToken | None:
        data = self._backend.get_json(f"{_KEY_ACCESS}{token}")
        if data is None:
            return None
        stored = _access_from_dict(data)
        if stored.expires_at < int(time.time()):
            return None
        return stored

    def load_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: str,
    ) -> RefreshToken | None:
        data = self._backend.get_json(f"{_KEY_REFRESH}{refresh_token}")
        if data is None:
            return None
        stored = _refresh_from_dict(data)
        if stored.client_id != client.client_id:
            return None
        if stored.expires_at < int(time.time()):
            return None
        return RefreshToken(
            token=stored.token,
            client_id=stored.client_id,
            scopes=stored.scopes,
            expires_at=stored.expires_at,
        )

    def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: RefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        # Atomic pop so concurrent refreshes cannot both mint token pairs.
        data = self._backend.pop_json(f"{_KEY_REFRESH}{refresh_token.token}")
        if data is None:
            raise ValueError("Refresh token not found")
        stored = _refresh_from_dict(data)
        if stored.client_id != client.client_id:
            raise ValueError("Refresh token not found")
        if stored.expires_at < int(time.time()):
            raise ValueError("Refresh token expired")

        requested_scopes = scopes or stored.scopes
        if not set(requested_scopes).issubset(set(stored.scopes or requested_scopes)):
            raise ValueError("Requested scopes exceed granted scopes")

        if stored.access_token:
            self._backend.delete(f"{_KEY_ACCESS}{stored.access_token}")

        return self._issue_token_pair(
            client_id=client.client_id,
            scopes=list(requested_scopes),
            cartesia_credential=stored.cartesia_credential,
            cartesia_admin_credential=stored.cartesia_admin_credential,
            owner_id=stored.owner_id,
            user_id=stored.user_id,
        )

    def revoke_token(self, token: str) -> None:
        access = self._backend.get_json(f"{_KEY_ACCESS}{token}")
        if access is not None:
            stored = _access_from_dict(access)
            self._backend.delete(f"{_KEY_ACCESS}{token}")
            if stored.refresh_token:
                self._backend.delete(f"{_KEY_REFRESH}{stored.refresh_token}")
            return

        refresh = self._backend.get_json(f"{_KEY_REFRESH}{token}")
        if refresh is not None:
            stored_refresh = _refresh_from_dict(refresh)
            self._backend.delete(f"{_KEY_REFRESH}{token}")
            if stored_refresh.access_token:
                self._backend.delete(f"{_KEY_ACCESS}{stored_refresh.access_token}")


def configure_oauth_store_from_env(
    *,
    hosted: bool,
    redis_url: str | None,
    encryption_keys: str | None,
) -> OAuthStore:
    """Configure the module singleton; fail closed when hosted without Redis or keys.

    ``encryption_keys`` is a comma-separated list of Fernet keys. The first
    encrypts new entries; the rest only decrypt, which allows key rotation.
    """
    if hosted:
        if not redis_url:
            raise RuntimeError(
                "REDIS_URL is required when MCP_HOSTED=1 "
                "(hosted MCP OAuth state must persist across deploys)"
            )
        keys = [
            key.strip() for key in (encryption_keys or "").split(",") if key.strip()
        ]
        if not keys:
            raise RuntimeError(
                "MCP_CREDENTIAL_ENCRYPTION_KEYS is required when MCP_HOSTED=1 "
                "(stored Cartesia credentials are encrypted at rest)"
            )
        backend = RedisBackend(redis_url, CredentialCipher(keys))
        rewritten = backend.encrypt_stored_credentials()
        if rewritten:
            logger.info("Encrypted %d stored OAuth entries", rewritten)
        oauth_store.use_backend(backend)
    else:
        oauth_store.use_backend(MemoryBackend())
    return oauth_store


oauth_store = OAuthStore()
