from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.analyses import owned
from app.api.deps import current_user, err
from app.core.config import get_settings
from app.core.db import get_db
from app.inference import interpretation as I
from app.models import Analysis, AnalysisKind, AnalysisStatus, AuditLog, Feedback, Report, User
from app.security.core import limiter, new_token, token_hash
from app.services.report_pdf import build_pdf

router = APIRouter(tags=["reports"])


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


@router.get("/analyses/{analysis_id}/report")
def download_report(analysis_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = owned(db, user, analysis_id)
    if a.status != AnalysisStatus.completed or not a.prediction:
        raise err(409, "not_ready", "The analysis has no completed result yet.")
    raw = new_token()  # verification link for the QR code: verdict only, 30 days, revocable
    db.add(Report(analysis_id=a.id, share_token_hash=token_hash(raw), share_expires_at=datetime.now(timezone.utc) + timedelta(days=30)))
    db.add(AuditLog(actor_id=user.id, action="share_created", target=str(a.id)))
    db.commit()
    return Response(build_pdf(a, f"{get_settings().frontend_base_url}/verify/{raw}"), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="ewunet-report-{str(a.id)[:8]}.pdf"'})


class ShareIn(BaseModel):
    expires_hours: int = Field(default=72, ge=1, le=24 * 30)


@router.post("/analyses/{analysis_id}/share", status_code=201)
def create_share(analysis_id: UUID, body: ShareIn | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The token is returned once and only its hash is stored. The public page shows the verdict only."""
    a = owned(db, user, analysis_id)
    if a.status != AnalysisStatus.completed:
        raise err(409, "not_ready", "The analysis has no completed result yet.")
    hours = (body or ShareIn()).expires_hours
    raw = new_token()
    exp = datetime.now(timezone.utc) + timedelta(hours=hours)
    db.add(Report(analysis_id=a.id, share_token_hash=token_hash(raw), share_expires_at=exp))
    db.add(AuditLog(actor_id=user.id, action="share_created", target=str(a.id)))
    db.commit()
    return {"url": f"{get_settings().frontend_base_url}/verify/{raw}", "token": raw, "expires_at": exp}


@router.delete("/analyses/{analysis_id}/share", status_code=204)
def revoke_shares(analysis_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = owned(db, user, analysis_id)
    for r in db.scalars(select(Report).where(Report.analysis_id == a.id, Report.revoked_at.is_(None))):
        r.revoked_at = datetime.now(timezone.utc)
    db.commit()


@router.get("/public/reports/{token}")
def public_report(token: str, request: Request, response: Response, db: Session = Depends(get_db)):
    """Unauthenticated. Exposes ONLY: type, result category, plain-language meaning, model version, date, limitations.
    Never the file, file name, user, raw score, provider, or per-frame data."""
    ip = f"public:{request.client.host if request.client else 'x'}"
    if limiter.blocked(ip, 60, 60):
        raise err(429, "rate_limited", "Too many requests.")
    limiter.hit(ip, 60)
    r = db.scalar(select(Report).where(Report.share_token_hash == token_hash(token)))
    a = db.get(Analysis, r.analysis_id) if r else None
    if not r or r.revoked_at or _aware(r.share_expires_at) <= datetime.now(timezone.utc) or not a or a.deleted_at or not a.prediction:
        raise err(404, "not_found", "This report link is invalid or has expired.")
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    notes = {AnalysisKind.image: [I.DEEPFAKE_NOTE], AnalysisKind.video: [I.DEEPFAKE_NOTE, I.VIDEO_NOTE], AnalysisKind.receipt: [I.RECEIPT_NOTE]}[a.kind]
    return {"type": a.kind.value, "label": a.prediction.label, "summary": I.PLAIN.get(a.prediction.label, ""),
            "model_version": a.model_version, "analysed_at": a.completed_at, "expires_at": r.share_expires_at,
            "limitations": notes, "disclaimer": I.DISCLAIMER}


class FeedbackIn(BaseModel):
    says_incorrect: bool
    comment: str = Field(default="", max_length=1000)


@router.post("/analyses/{analysis_id}/feedback", status_code=204)
def feedback(analysis_id: UUID, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Stored as the user's opinion. It is never used as a training label or to change a result."""
    a = owned(db, user, analysis_id)
    fb = db.scalar(select(Feedback).where(Feedback.analysis_id == a.id, Feedback.user_id == user.id))
    if fb:
        fb.says_incorrect, fb.comment = body.says_incorrect, body.comment
    else:
        db.add(Feedback(analysis_id=a.id, user_id=user.id, says_incorrect=body.says_incorrect, comment=body.comment))
    db.commit()
