"""Analysis execution. `run_analysis` is a plain function so the same code runs in a thread (local PC),
inline (tests) or inside a Celery task (production, Phase 6). One worker thread only: two heavy models
in RAM at once is what exhausts a PC without a GPU."""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import UUID

from app.core import db as dbm
from app.core.config import get_settings
from app.inference import interpretation as I
from app.inference.base import InferenceError, ModelUnavailable, Result
from app.models import Analysis, AnalysisKind, AnalysisStatus, Prediction, UploadedFile
from app.services.face_gate import has_face
from app.services.runtime import get_registry
from app.services.storage import get_storage
from app.services.uploads import decode_rgb

log = logging.getLogger("ewunet.jobs")
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="infer")


def enqueue(analysis_id: UUID) -> None:
    backend = get_settings().job_backend
    if backend == "sync":
        run_analysis(analysis_id)
    elif backend == "thread":
        _pool.submit(run_analysis, analysis_id)
    else:  # pragma: no cover
        raise RuntimeError("celery backend is added in Phase 6")


def _analyse_image(rgb) -> Result:
    s = get_settings()
    reg = get_registry()
    if s.face_gate and not has_face(rgb):
        m = reg.get("deepfake")
        return Result(label=I.INCONCLUSIVE, score=None, threshold=None, model_key="deepfake", model_version=m.version,
                      details={"reason": "no_face_detected", "note": "No face was found, so the face-trained model was not run."})
    res = reg.get("deepfake").predict(rgb)
    if res.label == I.LIKELY_MANIPULATED:  # Model 3 only runs on images judged fake
        try:
            ft = reg.get("fake_type").predict(rgb)
            res.details["fake_type"] = ft.details
            res.details["fake_type_label"] = ft.label
        except InferenceError as e:  # includes ModelUnavailable; the Model 1 verdict is still valid
            res.details["fake_type_status"] = e.code
    return res


def run_analysis(analysis_id: UUID) -> None:
    db = dbm._SessionLocal()
    try:
        a = db.get(Analysis, analysis_id)
        if not a or a.deleted_at:
            return
        a.status = AnalysisStatus.processing
        db.commit()
        try:
            if a.kind == AnalysisKind.video:
                from app.workers.video import run_video
                run_video(db, a)
            else:
                f = db.get(UploadedFile, a.file_id)
                rgb = decode_rgb(get_storage().read(f.storage_key))
                res = _analyse_image(rgb) if a.kind == AnalysisKind.image else get_registry().get("receipt").predict(rgb)
                a.model_key, a.model_version = res.model_key, res.model_version
                db.add(Prediction(analysis_id=a.id, score=res.score, threshold=res.threshold, label=res.label,
                                  fake_type=res.details.get("fake_type_label"), details=res.details))
                a.status = AnalysisStatus.completed
        except InferenceError as e:
            a.status, a.error_code = AnalysisStatus.failed, e.code
        except Exception:  # noqa: BLE001
            log.exception("analysis %s crashed", analysis_id)  # no file content in the log
            a.status, a.error_code = AnalysisStatus.failed, "internal_error"
        a.completed_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def recover_interrupted() -> int:
    """Run at API/worker start. Jobs that were 'processing' when the process died cannot be resumed
    (partial frame data is discarded) -> mark failed so the user can retry; 'queued' jobs are re-enqueued."""
    from sqlalchemy import select
    db = dbm._SessionLocal()
    try:
        n = 0
        for a in db.scalars(select(Analysis).where(Analysis.status == AnalysisStatus.processing, Analysis.deleted_at.is_(None))):
            a.status, a.error_code, a.completed_at = AnalysisStatus.failed, "interrupted", datetime.now(timezone.utc)
            n += 1
        queued = [a.id for a in db.scalars(select(Analysis).where(Analysis.status == AnalysisStatus.queued, Analysis.deleted_at.is_(None)))]
        db.commit()
    finally:
        db.close()
    for i in queued:
        enqueue(i)
    return n + len(queued)
