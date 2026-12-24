"""Check that the real model files load and run.  Run from the backend folder, in the environment that has torch installed:

    python -m scripts.check_models                      # loads every enabled model
    python -m scripts.check_models --image face.jpg     # also runs every enabled model on that image

Prints only technical facts (versions, thresholds, timings). It never prints image content.
Paste the whole output back to Claude if anything fails."""
import argparse
import json
import sys
import time
import traceback

import numpy as np

from app.core.config import get_settings
from app.inference.base import InferenceError
from app.inference.registry import Registry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image")
    args = ap.parse_args()
    s = get_settings()
    print("registry:", s.model_registry.resolve())
    try:
        import torch
        print("torch:", torch.__version__, "| cuda:", torch.cuda.is_available())
    except ImportError:
        print("torch: NOT INSTALLED")
    reg = Registry(s.model_registry)
    img = None
    if args.image:
        from PIL import Image, ImageOps
        img = np.asarray(ImageOps.exif_transpose(Image.open(args.image)).convert("RGB"))
        print("image:", img.shape)
    bad = 0
    for key in ("deepfake", "receipt", "fake_type"):
        print(f"\n== {key}")
        try:
            t = time.time()
            m = reg.get(key)
            print(f"loaded in {time.time() - t:.1f}s | version: {m.version}")
            for a in ("th_balanced", "th_strict", "cfg", "bundle_meta", "device", "classes", "temperature"):
                v = getattr(m, a, None)
                if v is not None:
                    print(f"  {a}:", json.dumps(v, default=str)[:300] if isinstance(v, (dict, list)) else v)
            if img is not None:
                t = time.time()
                r = m.predict(img)
                print(f"  predict ok in {time.time() - t:.1f}s -> label={r.label} score={r.score} threshold={r.threshold}")
                if key == "fake_type":
                    print("  probabilities:", r.details["probabilities"])
        except InferenceError as e:
            print(f"  not available: {e.code}: {e.message}")
            if key != "fake_type":
                bad += 1
        except Exception:  # noqa: BLE001
            bad += 1
            print("  FAILED:")
            traceback.print_exc(limit=4)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())