from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import COOKIE, current_session, err
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, AuthToken, SessionRow, User, UserPreference
from app.schemas.auth import EmailIn, LoginIn, LoginOut, MfaLoginIn, MfaRequiredOut, RegisterIn, ResetIn, TokenIn, UserOut
from app.security.core import (csrf_for, hash_password, limiter, needs_rehash, new_token,
                               password_problems, token_hash, verify_password)
from app.security import totp
from app.services.mailer import send_email

router = APIRouter(prefix="/auth", tags=["auth"])


def _now():
    return datetime.now(timezone.utc)


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, role=u.role.value, locale=u.locale,
                   email_verified=u.email_verified_at is not None, created_at=u.created_at,
                   mfa_enabled=u.totp_enabled_at is not None)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _issue_token(db: Session, user: User, purpose: str, ttl: timedelta) -> str:
    raw = new_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=token_hash(raw), expires_at=_now() + ttl))
    return raw


def _use_token(db: Session, raw: str, purpose: str) -> User | None:
    t = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash(raw), AuthToken.purpose == purpose))
    if not t or t.used_at:
        return None
    exp = t.expires_at if t.expires_at.tzinfo else t.expires_at.replace(tzinfo=timezone.utc)
    if exp <= _now():
        return None
    t.used_at = _now()
    return db.get(User, t.user_id)


def verify_second_factor(u: User, code: str) -> bool:
    """Accepts a current authenticator code (never the same step twice) or an unused recovery code (once)."""
    step = totp.verify(u.totp_secret, code, last_step=u.totp_last_step) if u.totp_secret else None
    if step is not None:
        u.totp_last_step = step
        return True
    h = totp.recovery_hash(code)
    if h in (u.recovery_hashes or []):
        u.recovery_hashes = [x for x in u.recovery_hashes if x != h]  # reassign so the change is saved
        return True
    return False


def _start_session(db: Session, u: User, response: Response) -> LoginOut:
    s = get_settings()
    raw = new_token()
    db.add(SessionRow(user_id=u.id, token_hash=token_hash(raw), expires_at=_now() + timedelta(hours=s.session_ttl_hours)))
    db.add(AuditLog(actor_id=u.id, action="login"))
    db.commit()
    response.set_cookie(COOKIE, raw, httponly=True, samesite="lax", secure=s.cookie_secure,
                        max_age=s.session_ttl_hours * 3600, path="/")
    return LoginOut(user=user_out(u), csrf_token=csrf_for(raw))


def _send_verify(db: Session, user: User, bg: BackgroundTasks):
    s = get_settings()
    raw = _issue_token(db, user, "verify", timedelta(hours=s.verify_token_ttl_hours))
    bg.add_task(send_email, user.email, "Verify your Ewunet AI email",
               f"Welcome to Ewunet AI.\n\nConfirm your email: {s.frontend_base_url}/verify-email?token={raw}\n\n"
               "If you did not create this account, ignore this message.")


@router.post("/register", status_code=202)
def register(body: RegisterIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    ip_key = f"reg:{_client_ip(request)}"
    if limiter.blocked(ip_key, 10, 3600):
        raise err(429, "rate_limited", "Too many attempts. Try again later.")
    limiter.hit(ip_key, 3600)
    email = body.email.lower()
    problems = password_problems(body.password, email)
    if problems:
        raise err(422, "weak_password", "Password needs: " + "; ".join(problems))
    if db.scalar(select(User).where(User.email == email)):
        # Same response as success -> no account enumeration. The real owner is told by email.
        bg.add_task(send_email, email, "Ewunet AI sign-up attempt",
                   "Someone tried to register with this email, but an account already exists. "
                   "If this was you, sign in or reset your password.")
    else:
        u = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name, locale=body.locale,
                 preferences=UserPreference())
        db.add(u)
        db.flush()
        _send_verify(db, u, bg)
        db.commit()
    return {"message": "If the address can be registered, a verification email has been sent."}


@router.post("/login", response_model=LoginOut | MfaRequiredOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    email = body.email.lower()
    key = f"login:{email}:{_client_ip(request)}"
    if limiter.blocked(key, s.login_max_failures, s.login_window_seconds):
        raise err(429, "rate_limited", "Too many failed attempts. Try again later.")
    u = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, u.password_hash if u else None)
    if not (u and ok and u.is_active and not u.deleted_at):
        limiter.hit(key, s.login_window_seconds)
        raise err(401, "invalid_credentials", "Incorrect email or password.")
    limiter.reset(key)
    if needs_rehash(u.password_hash):
        u.password_hash = hash_password(body.password)
    if u.totp_enabled_at:  # password was right, but no session until the second factor is proven
        mfa = _issue_token(db, u, "mfa", timedelta(minutes=5))
        db.commit()
        return MfaRequiredOut(mfa_token=mfa)
    return _start_session(db, u, response)


@router.post("/login/mfa", response_model=LoginOut)
def login_mfa(body: MfaLoginIn, response: Response, db: Session = Depends(get_db)):
    t = db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash(body.mfa_token), AuthToken.purpose == "mfa"))
    exp = t.expires_at if t is not None and t.expires_at.tzinfo else (t.expires_at.replace(tzinfo=timezone.utc) if t is not None else None)
    if t is None or t.used_at or exp <= _now():
        raise err(400, "invalid_token", "This sign-in step has expired. Please sign in again.")
    u = db.get(User, t.user_id)
    if not (u and u.is_active and not u.deleted_at and u.totp_enabled_at):
        raise err(400, "invalid_token", "This sign-in step has expired. Please sign in again.")
    key = f"mfa:{u.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many wrong codes. Try again later.")
    if not verify_second_factor(u, body.code):
        limiter.hit(key, 900)
        raise err(401, "invalid_code", "That code is not correct.")
    t.used_at = _now()
    limiter.reset(key)
    return _start_session(db, u, response)


@router.post("/logout", status_code=204)
def logout(response: Response, sess: SessionRow = Depends(current_session), db: Session = Depends(get_db)):
    sess.revoked_at = _now()
    db.commit()
    response.delete_cookie(COOKIE, path="/")


@router.get("/csrf")
def csrf(token: str | None = Cookie(default=None, alias=COOKIE), sess: SessionRow = Depends(current_session)):
    return {"csrf_token": csrf_for(token)}


@router.post("/forgot-password", status_code=202)
def forgot(body: EmailIn, request: Request, bg: BackgroundTasks, db: Session = Depends(get_db)):
    ip_key = f"forgot:{_client_ip(request)}"
    if limiter.blocked(ip_key, 5, 3600):
        raise err(429, "rate_limited", "Too many attempts. Try again later.")
    limiter.hit(ip_key, 3600)
    s = get_settings()
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if u and u.is_active and not u.deleted_at:
        raw = _issue_token(db, u, "reset", timedelta(minutes=s.reset_token_ttl_minutes))
        db.commit()
        bg.add_task(send_email, u.email, "Reset your Ewunet AI password",
                   f"Reset your password: {s.frontend_base_url}/reset-password?token={raw}\n\n"
                   f"This link expires in {s.reset_token_ttl_minutes} minutes and works once. "
                   "If you did not ask for this, ignore this message.")
    return {"message": "If that email has an account, a reset link has been sent."}


@router.post("/reset-password", status_code=204)
def reset(body: ResetIn, db: Session = Depends(get_db)):
    u = _use_token(db, body.token, "reset")
    if not u:
        raise err(400, "invalid_token", "This link is invalid or has expired.")
    problems = password_problems(body.password, u.email)
    if problems:
        db.rollback()
        raise err(422, "weak_password", "Password needs: " + "; ".join(problems))
    u.password_hash = hash_password(body.password)
    for srow in db.scalars(select(SessionRow).where(SessionRow.user_id == u.id, SessionRow.revoked_at.is_(None))):
        srow.revoked_at = _now()  # sign out everywhere
    db.add(AuditLog(actor_id=u.id, action="password_reset"))
    db.commit()


@router.post("/verify-email", status_code=204)
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    u = _use_token(db, body.token, "verify")
    if not u:
        raise err(400, "invalid_token", "This link is invalid or has expired.")
    u.email_verified_at = _now()
    db.commit()
