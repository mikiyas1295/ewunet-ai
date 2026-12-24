"""Video job: sequential decode, sample 1 frame per interval, score in memory (no frame files are written,
so there is nothing to clean up on disk), aggregate, persist."""
import logging
import time
from datetime import datetime, timezone

import cv2

from app.core.config import get_settings
from app.inference.base import InferenceError
from app.models import Analysis, AnalysisStatus, Prediction, UploadedFile, VideoFrameResult
from app.services.face_gate import has_face
from app.services.runtime import get_registry
from app.services.storage import get_storage
from app.services.video_agg import FrameScore, aggregate

log = logging.getLogger("ewunet.video")


def sample_frames(path, interval_s: float, max_frames: int, deadline: float):
    """Yields (idx, timestamp_s, rgb) for frames at t = 0, interval, 2*interval ... Sequential grab/retrieve
    is used instead of seeking because seeking is inaccurate for many codecs."""
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        pos, k = 0, 0
        while k < max_frames:
            target = round(k * interval_s * fps)
            if time.monotonic() > deadline:
                raise InferenceError("timeout", "Video processing took too long.")
            while pos < target:
                if not cap.grab():
                    return
                pos += 1
            ok, bgr = cap.read()
            pos += 1
            if not ok:
                return
            yield k, pos / fps - 1 / fps, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            k += 1
    finally:
        cap.release()


def run_video(db, a: Analysis) -> None:
    s = get_settings()
    f = db.get(UploadedFile, a.file_id)
    path = get_storage().path(f.storage_key)
    model = get_registry().get("deepfake")
    deadline = time.monotonic() + s.video_job_timeout_s
    expected = min(s.video_max_frames, int((f.duration_s or s.max_video_seconds) / s.video_frame_interval_s) + 1)
    a.frames_total, a.frames_done = expected, 0
    db.commit()
    scores: list[FrameScore] = []
    th_bal = th_strict = None
    for idx, t, rgb in sample_frames(path, s.video_frame_interval_s, s.video_max_frames, deadline):
        a_deleted = db.execute(Analysis.__table__.select().with_only_columns(Analysis.deleted_at).where(Analysis.id == a.id)).scalar()
        if a_deleted:  # user deleted it while it was running: stop quietly
            return
        if s.face_gate and not has_face(rgb):
            score = None
        else:
            res = model.predict(rgb)
            score, th_strict = res.score, res.threshold
            th_bal = res.details.get("threshold_balanced", res.threshold)
        scores.append(FrameScore(idx, round(t, 3), score))
        a.frames_done = idx + 1
        if idx % 5 == 0:
            db.commit()  # progress visible to polling clients
    if not scores:
        raise InferenceError("corrupt_video", "No frames could be read from the video.")
    if th_strict is None:  # nothing was scored (e.g. no faces anywhere): thresholds still come from the model
        res_cfg = getattr(model, "th_strict", None), getattr(model, "th_balanced", None)
        th_strict, th_bal = res_cfg[0] if res_cfg[0] is not None else 1.0, res_cfg[1] if res_cfg[1] is not None else 1.0
    agg = aggregate(scores, th_bal, th_strict)
    for fs in scores:
        db.add(VideoFrameResult(analysis_id=a.id, idx=fs.idx, timestamp_s=fs.t, score=fs.score,
                                face_found=fs.score is not None, flagged=fs.score is not None and fs.score >= th_strict))
    a.model_key, a.model_version = model.key, model.version
    a.frames_total = a.frames_done = len(scores)
    db.add(Prediction(analysis_id=a.id, score=agg["score"], threshold=th_strict, label=agg["label"], details=agg["summary"]))
    a.status = AnalysisStatus.completed
