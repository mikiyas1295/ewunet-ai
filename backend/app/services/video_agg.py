"""Video-level aggregation. Pure function, no I/O.

IMPORTANT: the cut-offs below (marked DESIGN) are engineering choices made by us, NOT validated on data.
Only the per-frame threshold comes from the model developer. They should be re-tuned on labelled videos
before anyone relies on the video verdict. The result always carries `method` so reports can state this.

Why not a plain mean: one manipulated segment in a long clean video barely moves the mean, while a few
noisy frames can inflate it. We therefore look at (a) the share of frames over the strict threshold,
(b) the longest consecutive run of such frames, and (c) the max / 90th percentile, and require BOTH
a sufficient share and a run before calling a video manipulated."""
from dataclasses import dataclass

import numpy as np

from app.inference import interpretation as I

MIN_ANALYZED_FRAMES = 3        # DESIGN: fewer scored frames -> inconclusive
MIN_ANALYZED_SHARE = 0.5       # DESIGN: at least half of sampled frames must have a usable face
MANIPULATED_SHARE = 0.30       # DESIGN
MANIPULATED_RUN = 3            # DESIGN: consecutive sampled frames
SUSPICIOUS_SHARE = 0.10        # DESIGN
SUSPICIOUS_RUN = 2             # DESIGN
SUSPICIOUS_ABOVE_BALANCED = 0.5  # DESIGN: share of frames above the balanced threshold


@dataclass
class FrameScore:
    idx: int
    t: float
    score: float | None  # None = no face / not scored


def aggregate(frames: list[FrameScore], th_balanced: float, th_strict: float) -> dict:
    sampled = len(frames)
    scored = [f for f in frames if f.score is not None]
    n = len(scored)
    summary = {
        "method": "share-over-strict-threshold + longest-run (cut-offs are unvalidated design choices)",
        "frames_sampled": sampled, "frames_scored": n, "frames_skipped_no_face": sampled - n,
        "threshold_strict": th_strict, "threshold_balanced": th_balanced,
    }
    flagged = [f for f in scored if f.score >= th_strict]
    run = best = 0
    for f in frames:  # runs are measured over time order; an unscored frame breaks a run
        run = run + 1 if (f.score is not None and f.score >= th_strict) else 0
        best = max(best, run)
    if n:
        sc = np.array([f.score for f in scored])
        share = len(flagged) / n
        summary.update(share_flagged=round(share, 4), longest_flagged_run=best, max_score=float(sc.max()),
                       p90_score=float(np.percentile(sc, 90)), mean_score=float(sc.mean()),
                       share_above_balanced=round(float((sc >= th_balanced).mean()), 4))
    summary["suspicious_timestamps"] = [round(f.t, 2) for f in sorted(flagged, key=lambda f: -f.score)[:10]]
    summary["suspicious_timestamps"].sort()

    if n < MIN_ANALYZED_FRAMES or n / max(sampled, 1) < MIN_ANALYZED_SHARE:
        label = I.INCONCLUSIVE
        summary["reason"] = "too_few_frames_with_faces"
    elif share >= MANIPULATED_SHARE and best >= MANIPULATED_RUN:
        label = I.LIKELY_MANIPULATED
    elif share >= SUSPICIOUS_SHARE or best >= SUSPICIOUS_RUN or summary["share_above_balanced"] >= SUSPICIOUS_ABOVE_BALANCED:
        label = I.SUSPICIOUS
    else:
        label = I.LIKELY_AUTHENTIC
    return {"label": label, "summary": summary, "score": summary.get("p90_score")}
