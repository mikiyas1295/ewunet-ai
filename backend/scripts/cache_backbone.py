"""One-time step: download the frozen DINOv2 backbone and save it next to the Model 1 file, so the
server never needs internet access or Hugging Face at runtime (and Docker images stay reproducible).

    python -m scripts.cache_backbone            # writes ..\model_artifacts\deepfake\dinov2_backbone.pt  (~350 MB)

Needs internet once. The file is a plain tensor dictionary and is loaded with weights_only=True."""
import sys
from pathlib import Path

import timm
import torch

NAME = "vit_base_patch14_reg4_dinov2.lvd142m"
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "model_artifacts" / "deepfake" / "dinov2_backbone.pt"
vit = timm.create_model(NAME, pretrained=True, num_classes=0, img_size=224)  # same call as the notebook
torch.save(vit.state_dict(), out)
print("saved:", out, f"({out.stat().st_size / 1e6:.0f} MB)")
