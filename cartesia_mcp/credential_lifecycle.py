"""Check whether a remembered Cartesia credential can be reused."""

from cartesia import APIStatusError

from cartesia_mcp.extra_api import get_whoami
from cartesia_mcp.sdk_setup import create_cartesia_client


def validate_reusable_cartesia_credential(cartesia_credential: str) -> bool:
    """Only a confirmed 401 means the credential is unusable.

    Other upstream failures propagate so reconnect does not mint a new key
    during an API outage or rate limit.
    """
    try:
        client = create_cartesia_client(cartesia_credential).with_options(
            timeout=5.0, max_retries=0
        )
        get_whoami(client)
        return True
    except APIStatusError as exc:
        if exc.status_code == 401:
            return False
        raise
