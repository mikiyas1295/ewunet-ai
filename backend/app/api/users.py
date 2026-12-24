from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import user_out, verify_second_factor
from app.api.deps import COOKIE, current_session, current_user, err
from app.core.db import get_db
from app.models import AuditLog, SessionRow, User
from pydantic import BaseModel, Field
from app.schemas.auth import PasswordChangeIn, UserOut, UserPatch
from app.security import totp
from app.security.core import hash_password, limiter, password_problems, verify_password

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def patch_me(body: UserPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return user_out(user)


@router.put("/me/password", status_code=204)
def change_password(body: PasswordChangeIn, sess: SessionRow = Depends(current_session), db: Session = Depends(get_db)):
    user = sess.user
    key = f"pwchange:{user.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many attempts. Try again later.")
    if not verify_password(body.current_password, user.password_hash):
        limiter.hit(key, 900)
        raise err(403, "invalid_credentials", "Current password is incorrect.")
    problems = password_problems(body.new_password, user.email)
    if problems:
        raise err(422, "weak_password", "Password needs: " + "; ".join(problems))
    user.password_hash = hash_password(body.new_password)
    for other in db.scalars(select(SessionRow).where(SessionRow.user_id == user.id, SessionRow.revoked_at.is_(None), SessionRow.id != sess.id)):
        other.revoked_at = datetime.now(timezone.utc)  # a stolen session must not survive a password change
    db.add(AuditLog(actor_id=user.id, action="password_changed"))
    db.commit()


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=200)


@router.delete("/me", status_code=204)
def delete_me(body: DeleteAccountIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deactivates the account, revokes sessions, and permanently deletes the user's stored files and results."""
    from app.models import Analysis, UploadedFile
    from app.services.storage import get_storage
    key = f"pwchange:{user.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many attempts. Try again later.")
    if not verify_password(body.password, user.password_hash):  # a hijacked session alone must not be able to wipe the account
        limiter.hit(key, 900)
        raise err(403, "invalid_credentials", "Password is incorrect.")
    now = datetime.now(timezone.utc)
    for f in db.scalars(select(UploadedFile).where(UploadedFile.user_id == user.id, UploadedFile.deleted_at.is_(None))):
        get_storage().delete(f.storage_key)
        f.deleted_at = now
    for a in db.scalars(select(Analysis).where(Analysis.user_id == user.id, Analysis.deleted_at.is_(None))):
        if a.prediction:
            db.delete(a.prediction)
        a.frames.clear()
        a.deleted_at = now
    user.deleted_at = datetime.now(timezone.utc)
    user.is_active = False
    # Scrub personal data from the account record itself, not just the files and results.
    user.email, user.full_name, user.password_hash = f"deleted-{user.id}@deleted.invalid", "", "!"
    user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
    user.recovery_hashes = []
    for s in db.scalars(select(SessionRow).where(SessionRow.user_id == user.id)):
        s.revoked_at = datetime.now(timezone.utc)
    db.add(AuditLog(actor_id=user.id, action="account_deleted"))
    db.commit()
    response.delete_cookie(COOKIE, path="/")


class PrefsIn(BaseModel):
    notify_email: bool
    retention_days: int = Field(ge=1, le=365)


@router.get("/me/preferences")
def get_prefs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = user.preferences
    return {"notify_email": p.notify_email, "retention_days": p.retention_days}


@router.put("/me/preferences")
def put_prefs(body: PrefsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.preferences.notify_email, user.preferences.retention_days = body.notify_email, body.retention_days
    db.commit()
    return body


@router.get("/me/stats")
def my_stats(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Real numbers from the user's own analyses (nothing is hardcoded)."""
    from sqlalchemy import func
    from app.models import Analysis, Prediction
    base = [Analysis.user_id == user.id, Analysis.deleted_at.is_(None)]
    by_kind = dict(db.execute(select(Analysis.kind, func.count()).where(*base).group_by(Analysis.kind)).all())
    by_label = dict(db.execute(select(Prediction.label, func.count()).join(Analysis, Analysis.id == Prediction.analysis_id).where(*base).group_by(Prediction.label)).all())
    failed = db.scalar(select(func.count()).where(*base, Analysis.status == "failed"))
    return {"total": sum(by_kind.values()), "by_kind": {k.value: v for k, v in by_kind.items()}, "by_label": by_label, "failed": failed}


def _require_password(user: User, password: str) -> None:
    key = f"pwchange:{user.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many attempts. Try again later.")
    if not verify_password(password, user.password_hash):
        limiter.hit(key, 900)
        raise err(403, "invalid_credentials", "Password is incorrect.")


class MfaSetupIn(BaseModel):
    password: str = Field(max_length=200)


class MfaCodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=32)


class MfaDisableIn(MfaCodeIn):
    password: str = Field(max_length=200)


@router.post("/me/mfa/setup")
def mfa_setup(body: MfaSetupIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Starts two-factor setup: returns a new secret. Nothing is enforced until /enable succeeds."""
    if user.totp_enabled_at:
        raise err(409, "mfa_already_enabled", "Two-factor sign-in is already on.")
    _require_password(user, body.password)
    user.totp_secret = totp.new_secret()
    db.commit()
    return {"secret": user.totp_secret, "otpauth_uri": totp.provisioning_uri(user.email, user.totp_secret)}


@router.post("/me/mfa/enable")
def mfa_enable(body: MfaCodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.totp_enabled_at:
        raise err(409, "mfa_already_enabled", "Two-factor sign-in is already on.")
    if not user.totp_secret:
        raise err(409, "mfa_not_started", "Start setup first.")
    key = f"mfa:{user.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many wrong codes. Try again later.")
    step = totp.verify(user.totp_secret, body.code)
    if step is None:
        limiter.hit(key, 900)
        raise err(400, "invalid_code", "That code is not correct.")
    codes = totp.new_recovery_codes()
    user.recovery_hashes = [totp.recovery_hash(c) for c in codes]
    user.totp_enabled_at, user.totp_last_step = datetime.now(timezone.utc), step
    db.add(AuditLog(actor_id=user.id, action="mfa_enabled"))
    db.commit()
    return {"recovery_codes": codes}  # shown once; only their hashes are stored


@router.post("/me/mfa/disable", status_code=204)
def mfa_disable(body: MfaDisableIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not user.totp_enabled_at:
        raise err(409, "mfa_not_enabled", "Two-factor sign-in is not on.")
    _require_password(user, body.password)
    key = f"mfa:{user.id}"
    if limiter.blocked(key, 5, 900):
        raise err(429, "rate_limited", "Too many wrong codes. Try again later.")
    if not verify_second_factor(user, body.code):
        limiter.hit(key, 900)
        raise err(401, "invalid_code", "That code is not correct.")
    user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
    user.recovery_hashes = []
    db.add(AuditLog(actor_id=user.id, action="mfa_disabled"))
    db.commit()
