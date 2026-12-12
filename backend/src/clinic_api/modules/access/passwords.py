"""Password hashing for access-owned account creation."""

from pwdlib import PasswordHash

_HASHER = PasswordHash.recommended()


def hash_password(plain: str) -> str:
    return _HASHER.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _HASHER.verify(plain, hashed)
    except (ValueError, TypeError):
        return False
