"""Admin API. Admins see accounts, counts, health and audit logs. They cannot see uploaded files,
file names, or receipt content: none of these endpoints return them."""
import shutil
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import err, require_admin
from app.core.config import get_settings
from app.core.db import get_db
from app.models import Analysis, AuditLog, Role, SessionRow, User
from app.security.core import limiter
from app.services.runtime import get_registry
from app.services.storage import get_storage

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
def dashboard(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    day = datetime.now(timezone.utc) - timedelta(hours=24)
    live = [Analysis.deleted_at.is_(None)]
    by = lambda col, *w: {getattr(k, "value", k): v for k, v in db.execute(select(col, func.count()).where(*live, *w).group_by(col)).all()}  # noqa: E731
    return {
        "users": {"total": db.scalar(select(func.count()).select_from(User).where(User.deleted_at.is_(None))),
                  "active": db.scalar(select(func.count()).select_from(User).where(User.deleted_at.is_(None), User.is_active.is_(True)))},
        "analyses": {"total": db.scalar(select(func.count()).select_from(Analysis).where(*live)),
                     "by_kind": by(Analysis.kind), "by_status": by(Analysis.status),
                     "last_24h": db.scalar(select(func.count()).select_from(Analysis).where(*live, Analysis.created_at >= day))},
        "failures_last_24h": by(Analysis.error_code, Analysis.status == "failed", Analysis.created_at >= day),
    }


@router.get("/users")
def users(q: str | None = Query(None, max_length=100), page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
          _: User = Depends(require_admin), db: Session = Depends(get_db)):
    cond = [User.deleted_at.is_(None)]
    if q:
        cond.append(User.email.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
    total = db.scalar(select(func.count()).select_from(User).where(*cond))
    rows = db.scalars(select(User).where(*cond).order_by(User.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    counts = dict(db.execute(select(Analysis.user_id, func.count()).where(Analysis.deleted_at.is_(None)).group_by(Analysis.user_id)).all())
    return {"total": total, "page": page, "page_size": page_size,
            "items": [{"id": u.id, "email": u.email, "role": u.role.value, "is_active": u.is_active, "created_at": u.created_at,
                       "email_verified": u.email_verified_at is not None, "analyses": counts.get(u.id, 0)} for u in rows]}


class UserAdminPatch(BaseModel):
    is_active: bool | None = None
    role: Role | None = None


@router.patch("/users/{user_id}")
def patch_user(user_id: UUID, body: UserAdminPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u or u.deleted_at:
        raise err(404, "not_found", "User not found.")
    if u.id == admin.id:
        raise err(409, "self_change", "Administrators cannot change their own role or status.")
    changes = body.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(u, k, v)
    if body.is_active is False:
        for s in db.scalars(select(SessionRow).where(SessionRow.user_id == u.id, SessionRow.revoked_at.is_(None))):
            s.revoked_at = datetime.now(timezone.utc)
    db.add(AuditLog(actor_id=admin.id, action="admin_user_changed", target=str(u.id), meta={k: getattr(v, "value", v) for k, v in changes.items()}))
    db.commit()
    return {"id": u.id, "role": u.role.value, "is_active": u.is_active}


@router.get("/system-health")
def system_health(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = get_settings()
    try:
        db.execute(text("select 1"))
        db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
    root = get_storage().root
    du = shutil.disk_usage(root)
    return {"database": db_ok, "models": get_registry().status(), "job_backend": s.job_backend,
            "storage": {"free_gb": round(du.free / 1e9, 2), "used_pct": round(100 * du.used / du.total, 1)},
            "limits": {"max_image_mb": s.max_image_bytes // 2**20, "max_video_mb": s.max_video_bytes // 2**20,
                       "max_video_seconds": s.max_video_seconds, "frame_interval_s": s.video_frame_interval_s}}


@router.get("/logs")
def logs(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), action: str | None = Query(None, max_length=60),
         _: User = Depends(require_admin), db: Session = Depends(get_db)):
    cond = [AuditLog.action == action] if action else []
    total = db.scalar(select(func.count()).select_from(AuditLog).where(*cond))
    rows = db.scalars(select(AuditLog).where(*cond).order_by(AuditLog.id.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return {"total": total, "items": [{"id": r.id, "actor_id": r.actor_id, "action": r.action, "target": r.target, "created_at": r.created_at, "meta": r.meta} for r in rows]}


@router.get("/rate-limits")
def rate_limits(_: User = Depends(require_admin)):
    s = get_settings()
    return {"active_keys_by_category": limiter.snapshot(),
            "policy": {"login_max_failures": s.login_max_failures, "login_window_s": s.login_window_seconds,
                       "uploads_per_hour": s.upload_rate_per_hour}, "note": "Counters are per API process."}


@router.get("/failures")
def failures(page_size: int = Query(50, ge=1, le=200), _: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Analysis).where(Analysis.status == "failed", Analysis.deleted_at.is_(None)).order_by(Analysis.created_at.desc()).limit(page_size)).all()
    return {"items": [{"id": a.id, "kind": a.kind.value, "error_code": a.error_code, "created_at": a.created_at, "user_id": a.user_id} for a in rows]}
