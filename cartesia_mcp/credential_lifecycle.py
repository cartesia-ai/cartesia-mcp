"""Invalidate remembered Cartesia credentials when they stop working."""

from __future__ import annotations

import logging

from cartesia import APIConnectionError, APIStatusError

from cartesia_mcp.extra_api import get_whoami
from cartesia_mcp.sdk_setup import create_cartesia_client

logger = logging.getLogger(__name__)


def validate_reusable_cartesia_credential(cartesia_credential: str) -> bool:
    """
    Return True if the bearer still authenticates; False when it should be forgotten.

    Connection failures raise so the client can retry without discarding a live key.
    """
    try:
        get_whoami(create_cartesia_client(cartesia_credential))
        return True
    except APIStatusError as exc:
        if exc.status_code != 401:
            logger.warning(
                "cartesia credential validation failed with status %s",
                exc.status_code,
            )
        return False
    except APIConnectionError:
        raise


def forget_hosted_session_client_credential() -> bool:
    """
    Clear the remembered client credential for the current MCP OAuth session.

    Returns True when owner/client were known and forget was attempted. Used after
    Cartesia API 401 so reconnect does not reuse a dead key.
    """
    try:
        from mcp.server.auth.middleware.auth_context import get_access_token
    except ImportError:
        return False
    access = get_access_token()
    if access is None:
        return False
    claims = access.claims or {}
    mcp_bearer = claims.get("mcp_access_token")
    if not isinstance(mcp_bearer, str) or not mcp_bearer:
        return False
    from cartesia_mcp.oauth_store import oauth_store

    stored = oauth_store.resolve_mcp_access_token(mcp_bearer)
    if stored is None or not stored.owner_id or not stored.client_id:
        return False
    oauth_store.forget_client_credential(stored.owner_id, stored.client_id)
    return True
