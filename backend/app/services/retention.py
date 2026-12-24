"""Retention: after the user's retention_days, the stored upload is deleted from disk. Results stay
(until the user deletes them). Run daily (cron / Celery beat in Phase 6): `python -m scripts.purge_expired`."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core import db as dbm
from app.models import UploadedFile, UserPreference
from app.services.storage import get_storage


def purge_expired(now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    db = dbm._SessionLocal()
    n = 0
    try:
        rows = db.execute(select(UploadedFile, UserPreference.retention_days)
                          .join(UserPreference, UserPreference.user_id == UploadedFile.user_id, isouter=True)
                          .where(UploadedFile.deleted_at.is_(None))).all()
        for f, days in rows:
            created = f.created_at if f.created_at.tzinfo else f.created_at.replace(tzinfo=timezone.utc)
            if created + timedelta(days=days if days is not None else 30) <= now:
                get_storage().delete(f.storage_key)
                f.deleted_at = now
                n += 1
        db.commit()
    finally:
        db.close()
    return n
