"""Time-based one-time passwords (RFC 6238, SHA-1, 6 digits, 30 s) and single-use recovery codes.
Standard-library only. Compatible with Google Authenticator, Microsoft Authenticator, Authy, etc."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _hotp(secret: str, counter: int, digits: int = 6) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    n = (struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** digits
    return str(n).zfill(digits)


def verify(secret: str, code: str, now: float | None = None, window: int = 1, last_step: int | None = None) -> int | None:
    """Returns the matched 30-second step, or None. A step at or before `last_step` is rejected so a code can't be replayed."""
    code = "".join((code or "").split())
    if not (code.isdigit() and len(code) == 6):
        return None
    step_now = int((time.time() if now is None else now) // 30)
    for s in range(step_now - window, step_now + window + 1):
        if hmac.compare_digest(_hotp(secret, s), code):
            return None if (last_step is not None and s <= last_step) else s
    return None


def provisioning_uri(email: str, secret: str, issuer: str = "Ewunet AI") -> str:
    label = quote(f"{issuer}:{email}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}&algorithm=SHA1&digits=6&period=30"


def new_recovery_codes(n: int = 8) -> list[str]:
    return [f"{secrets.token_hex(3)}-{secrets.token_hex(3)}" for _ in range(n)]


def recovery_hash(code: str) -> str:
    return hashlib.sha256((code or "").strip().lower().replace("-", "").encode()).hexdigest()
