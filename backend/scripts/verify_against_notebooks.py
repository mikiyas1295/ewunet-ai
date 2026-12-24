"""Equivalence check. For each image it runs (a) YOUR notebook / inference code, copied verbatim, and (b) the app's adapter,
with the same weights, and compares the numbers. It checks that the app reproduces your pipeline; it does NOT measure accuracy.

Run from the backend folder, venv active, models enabled in registry.json:
    python -m scripts.verify_against_notebooks C:\\path\\face1.jpg C:\\path\\ai_image.png C:\\path\\receipt.png
"""
import io
import json
import sys
from pathlib import Path

import numpy as np
import timm
import torch
import torch.nn as nn
from PIL import Image, ImageOps

from app.core.config import get_settings
from app.inference.fake_type import trusted_package_weights
from app.inference.registry import Registry

S = get_settings()
CFG = json.loads(S.model_registry.read_text())
ROOT = S.model_registry.resolve().parent
TOL = 1e-4
REG = Registry(S.model_registry)


def jpeg(im, q):  # notebook cell, verbatim
    b = io.BytesIO(); im.save(b, "JPEG", quality=q); b.seek(0)
    return Image.open(b).convert("RGB")


# ---------------- Model 1: notebook classes, verbatim ----------------
class LoRA(nn.Module):
    def __init__(self, base, r=8):
        super().__init__(); self.base = base
        self.a = nn.Linear(base.in_features, r, bias=False)
        self.b = nn.Linear(r, base.out_features, bias=False); nn.init.zeros_(self.b.weight)
    def forward(self, x): return self.base(x) + self.b(self.a(x))


class DinoBig(nn.Module):
    def __init__(self, r=32):
        super().__init__()
        self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1))
        self.register_buffer("std",  torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))
        self.vit = timm.create_model("vit_base_patch14_reg4_dinov2.lvd142m", pretrained=True, num_classes=0, img_size=224)
        for p in self.vit.parameters(): p.requires_grad = False
        for blk in self.vit.blocks:
            blk.attn.qkv = LoRA(blk.attn.qkv, r); blk.attn.proj = LoRA(blk.attn.proj, r)
            blk.mlp.fc1 = LoRA(blk.mlp.fc1, r); blk.mlp.fc2 = LoRA(blk.mlp.fc2, r)
        self.head = nn.Sequential(nn.LayerNorm(768), nn.Dropout(.3), nn.Linear(768, 1))
    def forward(self, x): return self.head(self.vit((x - self.mean) / self.std)).squeeze(1)


# ---------------- Model 3: notebook classes/functions, verbatim (LN mode) ----------------
class TypeNet(nn.Module):
    def __init__(self, NC=3):
        super().__init__()
        self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))
        self.vit = timm.create_model("vit_base_patch14_reg4_dinov2.lvd142m", pretrained=True, num_classes=0, img_size=224)
        for p in self.vit.parameters(): p.requires_grad = False
        for m in self.vit.modules():
            if isinstance(m, nn.LayerNorm):
                for p in m.parameters(): p.requires_grad = True
        self.head = nn.Sequential(nn.LayerNorm(768), nn.Dropout(.3), nn.Linear(768, NC))
    def forward(self, x): return self.head(self.vit((x - self.mean) / self.std))


def t_crop(im, mtcnn, margin=1.3):
    boxes, _ = mtcnn.detect(im)
    if boxes is None: return None
    x1, y1, x2, y2 = max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    s = int(min(margin * max(x2 - x1, y2 - y1), im.width, im.height))
    l = int(min(max((x1 + x2) / 2 - s / 2, 0), im.width - s))
    t = int(min(max((y1 + y2) / 2 - s / 2, 0), im.height - s))
    return im.crop((l, t, l + s, t + s)).resize((224, 224), Image.BICUBIC)


def report(name, ref, got, extra=""):
    d = float(np.max(np.abs(np.asarray(ref, float) - np.asarray(got, float))))
    print(f"  {name:10s} notebook={np.round(ref, 6)}  app={np.round(got, 6)}  max diff={d:.2e}  {'OK' if d < TOL else 'MISMATCH'} {extra}")
    return d < TOL


def main(paths):
    ok = True
    ref1 = ref2 = ref3 = mtcnn = None
    if CFG.get("deepfake", {}).get("enabled"):
        ref1 = DinoBig(); ck = torch.load(ROOT / CFG["deepfake"]["path"], map_location="cpu", weights_only=True)
        ref1.load_state_dict(ck["weights"], strict=False); ref1.eval()
    if CFG.get("fake_type", {}).get("enabled"):
        d = ROOT / CFG["fake_type"]["path"]; tc = json.loads((d / "config.json").read_text())
        ref3 = TypeNet(); ref3.load_state_dict(torch.load(d / CFG["fake_type"].get("weights", "T_ln.pt"), map_location="cpu", weights_only=True), strict=False); ref3.eval()
        import facenet_pytorch
        from facenet_pytorch import MTCNN
        with trusted_package_weights(torch, Path(facenet_pytorch.__file__).parent):
            mtcnn = MTCNN(keep_all=True, device="cpu")
    if CFG.get("receipt", {}).get("enabled"):
        import segmentation_models_pytorch as smp
        from app.inference.receipt_tiling import image_score, predict_map, prep_image
        d = ROOT / CFG["receipt"]["path"]; c = json.loads((d / "tamper_docs_thresholds.json").read_text())
        net = smp.Unet(c["encoder"], encoder_weights=None, in_channels=3, classes=1)  # inference.py, verbatim logic
        net.load_state_dict(torch.load(d / CFG["receipt"].get("weights", "tamper_docs_best.pt"), map_location="cpu", weights_only=True)); net.eval()
        mean, std = np.array(c["mean"], np.float32), np.array(c["std"], np.float32)
        def run(batch):
            x = ((batch.astype(np.float32) / 255 - mean) / std).transpose(0, 3, 1, 2)
            with torch.no_grad(): return torch.sigmoid(net(torch.from_numpy(x)).float())[:, 0].numpy()
        ref2 = lambda rgb: image_score(predict_map(run, prep_image(rgb, c["max_side"]), c["tile"], c["stride"]), c["topk_frac"], c.get("min_k", 100))

    for p in paths:
        print("\n" + p)
        pil = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); rgb = np.asarray(pil)
        if ref1 is not None:
            im = pil if pil.size == (224, 224) else pil.resize((224, 224), Image.BICUBIC)
            x = torch.from_numpy(np.array(jpeg(im, 90))).permute(2, 0, 1).float().unsqueeze(0) / 255
            with torch.no_grad(): r = torch.sigmoid(ref1(x)).item()
            ok &= report("deepfake", [r], [REG.get("deepfake").score(rgb)])
        if ref3 is not None:
            face = t_crop(pil, mtcnn)
            if face is None: print("  fake_type  no face found by the notebook's detector (adapter should also refuse)")
            else:
                x = torch.from_numpy(np.array(jpeg(face, 90))).permute(2, 0, 1).float().unsqueeze(0) / 255
                with torch.no_grad(): lg = ref3(x)
                pr = torch.softmax(lg / tc["temperature"], 1)[0].numpy()
                got = REG.get("fake_type").predict(rgb).details["probabilities"]
                ok &= report("fake_type", pr, [got[k] for k in tc["classes"]], str(tc["classes"]))
        if ref2 is not None:
            ok &= report("receipt", [ref2(rgb)], [REG.get("receipt").predict(rgb).score])
    print("\nRESULT:", "all adapters reproduce the notebook code" if ok else "MISMATCH FOUND, send this output to Claude")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1:]))
