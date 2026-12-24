"""Print the STRUCTURE of .pt files (keys, shapes, small values). Does not print weights.

    python -m scripts.inspect_pt ..\model_artifacts\deepfake\ewnetai_E2_small.pt ..\model_artifacts\deepfake\T_In.pt
"""
import sys

import torch


def show(obj, name="root", depth=0, limit=12):
    pad = "  " * depth
    if isinstance(obj, torch.Tensor):
        vals = f" values={obj.flatten().tolist()}" if obj.numel() <= 12 else ""
        print(f"{pad}{name}: tensor {tuple(obj.shape)} {obj.dtype}{vals}")
    elif isinstance(obj, dict):
        tensors = [k for k, v in obj.items() if isinstance(v, torch.Tensor)]
        print(f"{pad}{name}: dict with {len(obj)} entries ({len(tensors)} tensors)")
        if len(tensors) > 20 and depth > 0:  # a state dict: summarise
            n = sum(obj[k].numel() for k in tensors)
            print(f"{pad}  total tensor elements: {n:,} (~{n * 4 / 1e6:.1f} MB as float32)")
            for k in tensors[:6] + ["..."] + tensors[-6:]:
                print(f"{pad}  {k}" + (f": {tuple(obj[k].shape)}" if k != "..." else ""))
            others = [k for k in obj if k not in tensors]
        else:
            others = list(obj)
        for k in others[:limit]:
            show(obj[k], str(k), depth + 1, limit)
    elif isinstance(obj, (list, tuple)):
        print(f"{pad}{name}: {type(obj).__name__} of {len(obj)}: {str(obj)[:200]}")
    else:
        print(f"{pad}{name}: {type(obj).__name__} = {str(obj)[:200]}")


for path in sys.argv[1:]:
    print("=" * 70, "\n", path)
    try:
        show(torch.load(path, map_location="cpu", weights_only=True))
    except Exception as e:  # noqa: BLE001
        print("  could not load safely:", type(e).__name__, str(e)[:300])
