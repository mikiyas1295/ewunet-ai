"""Model 2 adapter: wraps the developer's TamperDetector logic (U-Net tiled inference) without changing it.
Provider (CBE/Telebirr) is user-selected: this model does not identify it."""
import json
from pathlib import Path

import cv2
import numpy as np

from app.inference import interpretation as I
from app.inference.base import InferenceError, ModelAdapter, ModelUnavailable, Result
from app.inference.receipt_tiling import image_score, predict_map, prep_image


def classify(score: float, thr: float, margin: float) -> str:
    """Same rule as the developer's inference.py."""
    if abs(score - thr) <= margin * thr:
        return I.INCONCLUSIVE
    return I.R_INDICATORS if score > thr else I.R_NONE


def find_regions(prob: np.ndarray, pixel_threshold: float, min_region_px: int = 40) -> list[dict]:
    mask = (prob > pixel_threshold).astype(np.uint8) * 255
    _, _, st, _ = cv2.connectedComponentsWithStats(mask)
    return [dict(x=int(s[0]), y=int(s[1]), w=int(s[2]), h=int(s[3]), area=int(s[4])) for s in st[1:] if s[4] >= min_region_px]


class ReceiptAdapter(ModelAdapter):
    key = "receipt"

    def __init__(self, model_dir: str | Path, options: dict | None = None):
        self.dir = Path(model_dir)
        self.weights_name = (options or {}).get("weights", "tamper_docs_best.pt")  # registry.json can override
        self.net = None

    def load(self) -> None:
        cfg_p, w_p = self.dir / "tamper_docs_thresholds.json", self.dir / Path(self.weights_name).name
        if not (cfg_p.exists() and w_p.exists()):
            raise ModelUnavailable("Receipt model files were not found.")
        try:
            import segmentation_models_pytorch as smp
            import torch
        except ImportError as e:  # pragma: no cover
            raise ModelUnavailable("PyTorch / segmentation-models-pytorch are not installed.") from e
        self.cfg = c = json.loads(cfg_p.read_text())
        self.version = c.get("model_version", "unknown")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        net = smp.Unet(c["encoder"], encoder_weights=None, in_channels=3, classes=1)
        net.load_state_dict(torch.load(w_p, map_location="cpu", weights_only=True))
        self.net = net.to(self.device).eval()
        self._torch = torch
        self.mean, self.std = np.array(c["mean"], np.float32), np.array(c["std"], np.float32)

    def _run(self, batch):
        torch = self._torch
        x = ((batch.astype(np.float32) / 255 - self.mean) / self.std).transpose(0, 3, 1, 2)
        with torch.no_grad():
            return torch.sigmoid(self.net(torch.from_numpy(x).to(self.device)).float())[:, 0].cpu().numpy()

    def predict(self, image_rgb) -> Result:
        if self.net is None:
            raise ModelUnavailable()
        c = self.cfg
        try:
            im = prep_image(image_rgb, c["max_side"])
            prob = predict_map(self._run, im, c["tile"], c["stride"])
        except Exception as e:  # noqa: BLE001 - converted to a safe error; details only in server log
            raise InferenceError("inference_failed", "The receipt could not be analysed.") from e
        score, thr = image_score(prob, c["topk_frac"], c.get("min_k", 100)), c["image_threshold"]
        label = classify(score, thr, c.get("inconclusive_margin", 0.15))
        regions = find_regions(prob, c["pixel_threshold"]) if label != I.R_NONE else []
        return Result(label=label, score=score, threshold=thr, model_key=self.key, model_version=self.version,
                      details={"regions": regions, "image_size": list(im.shape[:2]), "inconclusive_margin": c.get("inconclusive_margin", 0.15)},
                      artifacts={"heatmap": prob, "image": im})
