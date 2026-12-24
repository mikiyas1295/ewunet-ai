"""Password hashing, tokens, CSRF, rate limiting. Small, dependency-light, unit-tested."""
import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_ph = PasswordHasher()  # Argon2id defaults
# Verified against when the account does not exist, so login timing doesn't reveal valid emails.
_DUMMY_HASH = _ph.hash("not-a-real-password-for-timing")

_COMMON = {"password123", "1234567890", "qwertyuiop", "letmein123", "ewunet1234", "welcome123"}


def hash_password(p: str) -> str:
    return _ph.hash(p)


def verify_password(p: str, hashed: str | None) -> bool:
    try:
        return _ph.verify(hashed or _DUMMY_HASH, p) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(hashed: str) -> bool:
    return _ph.check_needs_rehash(hashed)


def password_problems(password: str, email: str = "") -> list[str]:
    s = get_settings()
    out = []
    if len(password) < s.password_min_length:
        out.append(f"at least {s.password_min_length} characters")
    if len(password) > 128:
        out.append("at most 128 characters")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        out.append("a letter and a digit")
    if password.lower() in _COMMON or len(set(password)) < 5:
        out.append("not a common or repetitive password")
    local = email.split("@")[0].lower()
    if len(local) >= 4 and local in password.lower():
        out.append("must not contain your email name")
    return out


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def csrf_for(session_token: str) -> str:
    """CSRF token bound to the session (HMAC), so it can't be reused across sessions."""
    return hmac.new(get_settings().secret_key.encode(), session_token.encode(), hashlib.sha256).hexdigest()


def csrf_ok(session_token: str, supplied: str | None) -> bool:
    return bool(supplied) and hmac.compare_digest(csrf_for(session_token), supplied)


class RateLimiter:
    """Sliding window, in-process. Interface is intentionally tiny so a Redis version can replace it
    when running several API replicas (documented limitation: per-process counters)."""

    def __init__(self):
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _prune(self, key: str, window: int, now: float):
        q = self._hits[key]
        while q and q[0] <= now - window:
            q.popleft()
        return q

    def blocked(self, key: str, limit: int, window: int) -> bool:
        with self._lock:
            return len(self._prune(key, window, time.monotonic())) >= limit

    def hit(self, key: str, window: int) -> None:
        with self._lock:
            now = time.monotonic()
            self._prune(key, window, now).append(now)

    def snapshot(self) -> dict[str, int]:
        """Active keys per category (login/reg/upload/...). Keys can contain emails, so they are never exposed."""
        with self._lock:
            out: dict[str, int] = defaultdict(int)
            for k, q in self._hits.items():
                if q:
                    out[k.split(':')[0]] += 1
            return dict(out)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


limiter = RateLimiter()
