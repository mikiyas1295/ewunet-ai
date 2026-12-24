from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user, err
from app.core.config import get_settings
from app.core.db import get_db
from app.inference import interpretation as I
from app.models import Analysis, AnalysisKind, AnalysisStatus, AuditLog, UploadedFile, User
from app.schemas.analysis import AnalysisOut, AnalysisPage, FrameOut, PredictionOut
from app.security.core import limiter
from app.services.storage import get_storage
from app.services.uploads import clean_name, read_capped, validate_image
from app.workers.jobs import enqueue

router = APIRouter(tags=["analyses"])


def to_out(a: Analysis, with_frames: bool = False) -> AnalysisOut:
    notes = {AnalysisKind.image: [I.DEEPFAKE_NOTE], AnalysisKind.video: [I.DEEPFAKE_NOTE, I.VIDEO_NOTE],
             AnalysisKind.receipt: [I.RECEIPT_NOTE]}[a.kind]
    pred = None
    if a.prediction:
        p = a.prediction
        pred = PredictionOut(label=p.label, summary=I.PLAIN.get(p.label, ""), score=p.score, threshold=p.threshold, details=p.details)
    return AnalysisOut(id=a.id, kind=a.kind.value, status=a.status.value, provider=a.provider, original_name=a.original_name,
                       model_key=a.model_key, model_version=a.model_version, error_code=a.error_code, created_at=a.created_at,
                       completed_at=a.completed_at, prediction=pred, frames_total=a.frames_total, frames_done=a.frames_done,
                       frames=[FrameOut(idx=f.idx, timestamp_s=f.timestamp_s, score=f.score, face_found=f.face_found, flagged=f.flagged) for f in a.frames] if with_frames and a.kind == AnalysisKind.video else None, notes=notes, disclaimer=I.DISCLAIMER)


def owned(db: Session, user: User, analysis_id: UUID) -> Analysis:
    """Every lookup is scoped by owner. Someone else's id returns 404, same as a missing one (no IDOR, no probing)."""
    a = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user.id, Analysis.deleted_at.is_(None)))
    if not a:
        raise err(404, "not_found", "Analysis not found.")
    return a


async def _create(db: Session, user: User, upload: UploadFile, kind: AnalysisKind, provider: str | None) -> AnalysisOut:
    s = get_settings()
    key = f"upload:{user.id}"
    if limiter.blocked(key, s.upload_rate_per_hour, 3600):
        raise err(429, "rate_limited", "Upload limit reached. Try again later.")
    limiter.hit(key, 3600)
    data = await read_capped(upload, s.max_image_bytes)
    info = validate_image(data)
    import hashlib
    storage_key = get_storage().save(data)
    f = UploadedFile(user_id=user.id, storage_key=storage_key, sha256=hashlib.sha256(data).hexdigest(),
                     mime=info.mime, size=len(data), width=info.width, height=info.height)
    db.add(f)
    db.flush()
    a = Analysis(user_id=user.id, kind=kind, status=AnalysisStatus.queued, file_id=f.id, provider=provider,
                 original_name=clean_name(upload.filename), model_key="deepfake" if kind == AnalysisKind.image else "receipt")
    db.add(a)
    db.add(AuditLog(actor_id=user.id, action=f"analysis_{kind.value}_created", target=str(a.id)))  # no filename, no content
    db.commit()
    enqueue(a.id)
    db.refresh(a)
    return to_out(a)


@router.post("/deepfake/image", response_model=AnalysisOut, status_code=202)
async def deepfake_image(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return await _create(db, user, file, AnalysisKind.image, None)


async def _create_video(db: Session, user: User, upload: UploadFile) -> AnalysisOut:
    from app.services.uploads import probe_video, stream_to_storage
    s = get_settings()
    key = f"upload:{user.id}"
    if limiter.blocked(key, s.upload_rate_per_hour, 3600):
        raise err(429, "rate_limited", "Upload limit reached. Try again later.")
    limiter.hit(key, 3600)
    storage_key, size, sha, mime = await stream_to_storage(upload, s.max_video_bytes)
    try:
        info = probe_video(get_storage().path(storage_key))
    except BaseException:
        get_storage().delete(storage_key)  # never keep a rejected file
        raise
    f = UploadedFile(user_id=user.id, storage_key=storage_key, sha256=sha, mime=mime, size=size,
                     width=info["width"], height=info["height"], duration_s=info["duration_s"])
    db.add(f)
    db.flush()
    a = Analysis(user_id=user.id, kind=AnalysisKind.video, status=AnalysisStatus.queued, file_id=f.id,
                 original_name=clean_name(upload.filename), model_key="deepfake")
    db.add(a)
    db.add(AuditLog(actor_id=user.id, action="analysis_video_created", target=str(a.id)))
    db.commit()
    enqueue(a.id)
    db.refresh(a)
    return to_out(a)


@router.post("/deepfake/video", response_model=AnalysisOut, status_code=202)
async def deepfake_video(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return await _create_video(db, user, file)


@router.get("/deepfake/video/{analysis_id}", response_model=AnalysisOut)
def video_status(analysis_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Polling endpoint: status + frames_done/frames_total while processing."""
    a = owned(db, user, analysis_id)
    if a.kind != AnalysisKind.video:
        raise err(404, "not_found", "Analysis not found.")
    return to_out(a, with_frames=a.status == AnalysisStatus.completed)


@router.post("/receipts/analyze", response_model=AnalysisOut, status_code=202)
async def receipt_analyze(provider: str = Form(..., pattern="^(cbe|telebirr)$"), file: UploadFile = File(...),
                          user: User = Depends(current_user), db: Session = Depends(get_db)):
    return await _create(db, user, file, AnalysisKind.receipt, provider)


@router.get("/analyses", response_model=AnalysisPage)
def list_analyses(kind: AnalysisKind | None = None, status: AnalysisStatus | None = None, q: str | None = Query(None, max_length=100),
                  date_from: datetime | None = None, date_to: datetime | None = None,
                  page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    cond = [Analysis.user_id == user.id, Analysis.deleted_at.is_(None)]
    if kind: cond.append(Analysis.kind == kind)
    if status: cond.append(Analysis.status == status)
    if date_from: cond.append(Analysis.created_at >= date_from)
    if date_to: cond.append(Analysis.created_at <= date_to)
    if q: cond.append(Analysis.original_name.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
    total = db.scalar(select(func.count()).select_from(Analysis).where(*cond))
    rows = db.scalars(select(Analysis).where(*cond).order_by(Analysis.created_at.desc()).limit(page_size).offset((page - 1) * page_size)).all()
    return AnalysisPage(items=[to_out(a) for a in rows], total=total, page=page, page_size=page_size)


@router.get("/analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return to_out(owned(db, user, analysis_id), with_frames=True)


@router.delete("/analyses/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Removes the stored file from disk immediately and soft-deletes the record (the prediction is dropped too)."""
    from datetime import timezone
    a = owned(db, user, analysis_id)
    now = datetime.now(timezone.utc)
    if a.file_id:
        f = db.get(UploadedFile, a.file_id)
        if f and not f.deleted_at:
            get_storage().delete(f.storage_key)
            f.deleted_at = now
    if a.prediction:
        db.delete(a.prediction)
    a.frames.clear()
    a.deleted_at = now
    db.add(AuditLog(actor_id=user.id, action="analysis_deleted", target=str(a.id)))
    db.commit()
