"""Model 1 adapter: DINOv2 ViT-B/14 (+LoRA) binary classifier, output = P(fake) as a raw score.

Two file formats are supported (detected automatically):
  A) "full bundle":  {"state_dict": <every weight>, "threshold_balanced", "threshold_95real", ...}
  B) "LoRA only":    {"weights": <only LoRA a/b + head tensors>, "threshold_balanced", "threshold_95real"}
     (the notebook's small export, ~18 MB). The frozen DINOv2 backbone is NOT in this file, so it is taken from
     a local backbone file (see scripts/cache_backbone.py) or, if that is absent, downloaded once through timm.
The small LoRA (qkv only) and big LoRA (qkv, proj, fc1, fc2) variants are told apart from the key names."""
import io
import re
from pathlib import Path

import numpy as np
from PIL import Image

from app.inference import interpretation as I
from app.inference.base import InferenceError, ModelAdapter, ModelUnavailable, Result

BACKBONE_NAME = "vit_base_patch14_reg4_dinov2.lvd142m"
_TRAINED = re.compile(r"(\.a\.weight$|\.b\.weight$|^head\.)")  # the only tensors a LoRA-only export may contain


def preprocess(image_rgb: np.ndarray, jpeg_quality: int = 90) -> np.ndarray:
    """Matches the notebook's eval path: bicubic resize to 224x224, then JPEG q90 round-trip.
    Returns a float32 CHW array in 0-1 (mean/std normalisation happens inside the model)."""
    im = Image.fromarray(image_rgb).convert("RGB")
    if im.size != (224, 224):
        im = im.resize((224, 224), Image.BICUBIC)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=jpeg_quality)
    buf.seek(0)
    arr = np.asarray(Image.open(buf).convert("RGB"), np.float32) / 255.0
    return arr.transpose(2, 0, 1)


def check_lora_only_keys(saved: set[str], model_keys: set[str]) -> None:
    """The saved tensors must be exactly the model's LoRA + head tensors: nothing missing, nothing extra.
    Raises ModelUnavailable with a clear message otherwise (wrong rank/variant/architecture)."""
    expected = {k for k in model_keys if _TRAINED.search(k)}
    if saved - model_keys:
        raise ModelUnavailable(f"Model file has tensors this architecture does not: {sorted(saved - model_keys)[:3]}")
    if expected - saved:
        raise ModelUnavailable(f"Model file is missing tensors: {sorted(expected - saved)[:3]}")
    if saved - expected:
        raise ModelUnavailable(f"Model file contains unexpected non-LoRA tensors: {sorted(saved - expected)[:3]}")


class DeepfakeAdapter(ModelAdapter):
    key = "deepfake"

    def __init__(self, bundle_path: str | Path, options: dict | None = None):
        self.path = Path(bundle_path)
        self.options = options or {}
        self.net = None

    def load(self) -> None:
        if not self.path.exists():
            raise ModelUnavailable("Deepfake model file was not found.")
        try:
            import timm
            import torch
            import torch.nn as nn
        except ImportError as e:  # pragma: no cover
            raise ModelUnavailable("PyTorch / timm are not installed.") from e

        class LoRA(nn.Module):  # identical to the notebook
            def __init__(self, base, r=8):
                super().__init__()
                self.base = base
                self.a = nn.Linear(base.in_features, r, bias=False)
                self.b = nn.Linear(r, base.out_features, bias=False)
                nn.init.zeros_(self.b.weight)

            def forward(self, x):
                return self.base(x) + self.b(self.a(x))

        class Net(nn.Module):
            def __init__(self, big: bool, r: int, backbone_state, pretrained: bool):
                super().__init__()
                self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1))
                self.register_buffer("std", torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))
                self.vit = timm.create_model(BACKBONE_NAME, pretrained=pretrained, num_classes=0, img_size=224)
                if backbone_state is not None:
                    self.vit.load_state_dict(backbone_state)  # strict: must match exactly
                for p in self.vit.parameters():
                    p.requires_grad = False
                for blk in self.vit.blocks:
                    blk.attn.qkv = LoRA(blk.attn.qkv, r)
                    if big:
                        blk.attn.proj, blk.mlp.fc1, blk.mlp.fc2 = LoRA(blk.attn.proj, r), LoRA(blk.mlp.fc1, r), LoRA(blk.mlp.fc2, r)
                self.head = nn.Sequential(nn.LayerNorm(768), nn.Dropout(.3), nn.Linear(768, 1))

            def forward(self, x):
                return self.head(self.vit((x - self.mean) / self.std)).squeeze(1)

        # weights_only=True: the file is data (tensors + numbers); refuse arbitrary pickled code.
        bundle = torch.load(self.path, map_location="cpu", weights_only=True)
        try:
            if "state_dict" in bundle:                                   # format A
                sd, lora_only = bundle["state_dict"], False
            elif "weights" in bundle:                                    # format B
                sd, lora_only = bundle["weights"], True
            else:
                raise ModelUnavailable("Unrecognised model file format (no 'state_dict' or 'weights').")
            big = any(".mlp.fc1.a." in k or ".mlp.fc1.base." in k for k in sd)
            rank = int(sd["vit.blocks.0.attn.qkv.a.weight"].shape[0])
            th_bal, th_strict = float(bundle["threshold_balanced"]), float(bundle["threshold_95real"])
        except KeyError as e:
            raise ModelUnavailable(f"Model file is missing an expected entry: {e}") from e

        if lora_only:
            bb_file = Path(self.options.get("backbone_path") or self.path.parent / "dinov2_backbone.pt")
            backbone = torch.load(bb_file, map_location="cpu", weights_only=True) if bb_file.exists() else None
            net = Net(big, rank, backbone, pretrained=backbone is None)  # pretrained=True downloads once via timm
            check_lora_only_keys(set(sd), set(net.state_dict()))
            net.load_state_dict(sd, strict=False)  # backbone + buffers are already in place; keys verified above
            self.backbone_source = "local file" if backbone is not None else "downloaded (timm/Hugging Face cache)"
        else:
            net = Net(big, rank, None, pretrained=False)
            net.load_state_dict(sd)  # strict
            self.backbone_source = "inside model file"
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.net, self._torch = net.to(self.device).eval(), torch
        self.th_balanced, self.th_strict = th_bal, th_strict
        self.version = f'{bundle.get("name", self.path.stem)}|{"lora-big" if big else "lora-small"}-r{rank}'
        self.bundle_meta = {k: bundle.get(k) for k in ("val_auc", "eval_preprocessing", "label") if k in bundle}

    def score(self, image_rgb) -> float:
        if self.net is None:
            raise ModelUnavailable()
        try:
            x = self._torch.from_numpy(preprocess(image_rgb)).unsqueeze(0).to(self.device)
            with self._torch.no_grad():
                return float(self._torch.sigmoid(self.net(x)).item())
        except Exception as e:  # noqa: BLE001
            raise InferenceError("inference_failed", "The image could not be analysed.") from e

    def predict(self, image_rgb) -> Result:
        s = self.score(image_rgb)
        label = I.deepfake_label(s, self.th_balanced, self.th_strict)
        return Result(label=label, score=s, threshold=self.th_strict, model_key=self.key, model_version=self.version,
                      details={"threshold_balanced": self.th_balanced, "threshold_strict": self.th_strict,
                               "score_meaning": "raw model score for 'fake' (uncalibrated)"})
