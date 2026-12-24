"""Model 3 adapter: type of manipulation (face_swap / partial / full), run ONLY on images Model 1 judged manipulated.

Built from the training notebook (T_ln, "LayerNorm + head tuned"):
  * architecture: DINOv2 ViT-B/14-reg4 backbone, every LayerNorm + a new head Sequential(LayerNorm, Dropout, Linear(768, 3)) trained;
    T_ln.pt stores ONLY those 54 trained tensors, so the frozen backbone comes from the shared backbone file.
  * input: training images were MTCNN face crops (largest face, square, margin 1.3) resized to 224 bicubic, JPEG q90.
    We repeat exactly that with facenet-pytorch's MTCNN (the same detector).
  * output: softmax(logits / temperature) where the temperature (0.583) was fitted on the validation set (see config.json).
    Class order is taken from config.json: ["face_swap", "partial", "full"]."""
import io
import json
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image

from app.inference.base import InferenceError, ModelAdapter, ModelUnavailable, Result
from app.inference.deepfake import BACKBONE_NAME

MARGIN = 1.3


@contextmanager
def trusted_package_weights(torch_module, package_dir):
    """facenet-pytorch ships its MTCNN weights (pnet/rnet/onet) in the old pre-1.6 pickle format, which PyTorch >= 2.6
    refuses to read under the safe default. For the duration of this block ONLY, files located inside that installed
    package directory are loaded with weights_only=False. Everything else (our own model files) keeps the safe default.
    Trust basis: these files come from the same pip package whose code we already run."""
    original = torch_module.load
    root = Path(package_dir).resolve()

    def load(f, *args, **kwargs):
        try:
            if Path(f).resolve().is_relative_to(root):
                kwargs["weights_only"] = False
        except (TypeError, OSError, ValueError):  # file objects etc.: leave the safe default
            pass
        return original(f, *args, **kwargs)

    torch_module.load = load
    try:
        yield
    finally:
        torch_module.load = original


def face_crop(im: Image.Image, boxes, margin: float = MARGIN) -> Image.Image | None:
    """The notebook's t_crop, with the detector separated out: largest face, square crop, margin, bicubic 224."""
    if boxes is None or len(boxes) == 0:
        return None
    x1, y1, x2, y2 = max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    s = int(min(margin * max(x2 - x1, y2 - y1), im.width, im.height))
    left = int(min(max((x1 + x2) / 2 - s / 2, 0), im.width - s))
    top = int(min(max((y1 + y2) / 2 - s / 2, 0), im.height - s))
    return im.crop((left, top, left + s, top + s)).resize((224, 224), Image.BICUBIC)


def to_tensor_array(face: Image.Image, jpeg_quality: int = 90) -> np.ndarray:
    buf = io.BytesIO()
    face.convert("RGB").save(buf, "JPEG", quality=jpeg_quality)
    buf.seek(0)
    return (np.asarray(Image.open(buf).convert("RGB"), np.float32) / 255.0).transpose(2, 0, 1)


def softmax_with_temperature(logits: np.ndarray, temperature: float) -> np.ndarray:
    z = np.asarray(logits, np.float64) / temperature
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


def expected_trained_keys(layernorm_module_names: list[str], head_keys: list[str]) -> set[str]:
    keys = {f"{n}.{p}" for n in layernorm_module_names for p in ("weight", "bias")}
    return keys | set(head_keys)


def check_keys(saved: set[str], expected: set[str]) -> None:
    if saved != expected:
        raise ModelUnavailable(f"Fake-type weights do not match the architecture "
                               f"(missing {sorted(expected - saved)[:3]}, unexpected {sorted(saved - expected)[:3]}).")


class FakeTypeAdapter(ModelAdapter):
    key = "fake_type"

    def __init__(self, model_dir: str | Path, options: dict | None = None):
        self.dir = Path(model_dir)
        self.options = options or {}
        self.net = None

    def load(self) -> None:
        cfg_p, w_p = self.dir / "config.json", self.dir / Path(self.options.get("weights", "T_ln.pt")).name
        if not (cfg_p.exists() and w_p.exists()):
            raise ModelUnavailable("Fake-type model files were not found (need config.json and T_ln.pt).")
        try:
            import timm
            import torch
            import torch.nn as nn
        except ImportError as e:  # pragma: no cover
            raise ModelUnavailable("PyTorch / timm are not installed.") from e
        try:
            from facenet_pytorch import MTCNN
        except ImportError as e:  # pragma: no cover
            raise ModelUnavailable("facenet-pytorch is not installed (pip install --no-deps facenet-pytorch).") from e

        self.cfg = cfg = json.loads(cfg_p.read_text())
        if cfg.get("backbone") != BACKBONE_NAME or cfg.get("mode", "").split(" ")[0] != "ln":
            raise ModelUnavailable("Unsupported fake-type model configuration.")
        self.classes = list(cfg["classes"])
        self.temperature = float(cfg["temperature"])
        self.jpeg_quality = int(cfg.get("eval_jpeg_quality", 90))

        class TypeNet(nn.Module):
            def __init__(self, n_classes, backbone_state):
                super().__init__()
                self.register_buffer("mean", torch.tensor([.485, .456, .406]).view(1, 3, 1, 1))
                self.register_buffer("std", torch.tensor([.229, .224, .225]).view(1, 3, 1, 1))
                self.vit = timm.create_model(BACKBONE_NAME, pretrained=backbone_state is None, num_classes=0, img_size=224)
                if backbone_state is not None:
                    self.vit.load_state_dict(backbone_state)
                self.head = nn.Sequential(nn.LayerNorm(768), nn.Dropout(.3), nn.Linear(768, n_classes))

            def forward(self, x):
                return self.head(self.vit((x - self.mean) / self.std))

        bb_file = self.options.get("backbone_path")
        backbone = torch.load(bb_file, map_location="cpu", weights_only=True) if bb_file and Path(bb_file).exists() else None
        net = TypeNet(len(self.classes), backbone)
        ln_names = [n for n, m in net.named_modules() if isinstance(m, nn.LayerNorm)]
        head_keys = [k for k in net.state_dict() if k.startswith("head.")]
        saved = torch.load(w_p, map_location="cpu", weights_only=True)
        check_keys(set(saved), expected_trained_keys(ln_names, head_keys))
        net.load_state_dict(saved, strict=False)  # everything else (backbone, buffers) is already in place
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.net, self._torch = net.to(self.device).eval(), torch
        import facenet_pytorch
        with trusted_package_weights(torch, Path(facenet_pytorch.__file__).parent):
            self.mtcnn = MTCNN(keep_all=True, device=self.device)  # same detector and defaults as the notebook
        self.version = f'{cfg.get("name", "T_ln")}|{cfg["mode"].split(" ")[0]}'

    def _boxes(self, im: Image.Image):
        boxes, _ = self.mtcnn.detect(im)
        return boxes

    def predict(self, image_rgb) -> Result:
        if self.net is None:
            raise ModelUnavailable()
        im = Image.fromarray(image_rgb).convert("RGB")
        try:
            face = face_crop(im, self._boxes(im))
            if face is None:
                raise InferenceError("no_face_for_type", "No face was found to classify the manipulation type.")
            x = self._torch.from_numpy(to_tensor_array(face, self.jpeg_quality)).unsqueeze(0).to(self.device)
            with self._torch.no_grad():
                logits = self.net(x).float().cpu().numpy()[0]
        except InferenceError:
            raise
        except Exception as e:  # noqa: BLE001
            raise InferenceError("inference_failed", "The manipulation type could not be determined.") from e
        probs = softmax_with_temperature(logits, self.temperature)
        top = int(probs.argmax())
        return Result(label=self.classes[top], score=float(probs[top]), threshold=None, model_key=self.key, model_version=self.version,
                      details={"probabilities": {c: round(float(p), 4) for c, p in zip(self.classes, probs)},
                               "calibration": f"softmax with temperature {self.temperature:.3f} fitted on the validation set",
                               "reported_by_developer": {k: self.cfg.get(k) for k in ("test_acc", "test_auc_ovr", "celebdf_acc", "unseen_generator_recall")}})
