from datetime import datetime, timezone

from fastapi import Cookie, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import Role, SessionRow, User
from app.security.core import csrf_ok, token_hash

COOKIE = "ewunet_session"
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


def err(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def current_session(request: Request, db: Session = Depends(get_db),
                    token: str | None = Cookie(default=None, alias=COOKIE),
                    x_csrf_token: str | None = Header(default=None)) -> SessionRow:
    if not token:
        raise err(401, "not_authenticated", "Please sign in.")
    row = db.scalar(select(SessionRow).where(SessionRow.token_hash == token_hash(token)))
    now = datetime.now(timezone.utc)
    exp = row.expires_at.replace(tzinfo=timezone.utc) if row and row.expires_at.tzinfo is None else (row.expires_at if row else None)
    if not row or row.revoked_at or exp <= now or not row.user.is_active or row.user.deleted_at:
        raise err(401, "not_authenticated", "Please sign in.")
    if request.method in UNSAFE and not csrf_ok(token, x_csrf_token):
        raise err(403, "csrf_failed", "Missing or invalid CSRF token.")
    return row


def current_user(s: SessionRow = Depends(current_session)) -> User:
    return s.user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != Role.admin:
        raise err(403, "forbidden", "Administrator access required.")
    return user
