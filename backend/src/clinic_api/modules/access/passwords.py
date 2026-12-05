"""Password hashing for access-owned account creation."""

from pwdlib import PasswordHash

_HASHER = PasswordHash.recommended()


def hash_password(plain: str) -> str:
    return _HASHER.hash(plain)
