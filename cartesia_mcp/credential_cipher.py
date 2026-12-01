"""Encryption at rest for Cartesia credentials held in the hosted OAuth store."""

from __future__ import annotations

from collections.abc import Sequence

from cryptography.fernet import Fernet, MultiFernet

_PREFIX = "fernet:"


def is_encrypted(value: str) -> bool:
    return value.startswith(_PREFIX)


class CredentialCipher:
    """Fernet encryption with rotation: the first key encrypts, every key decrypts."""

    def __init__(self, keys: Sequence[str]) -> None:
        self._fernet = MultiFernet([Fernet(key) for key in keys])

    def encrypt(self, plaintext: str) -> str:
        return _PREFIX + self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, value: str) -> str:
        """Return the plaintext; a value that is not encrypted is returned as is.

        Raises cryptography.fernet.InvalidToken when no configured key can decrypt it.
        """
        if not is_encrypted(value):
            return value
        return self._fernet.decrypt(value.removeprefix(_PREFIX).encode()).decode()
