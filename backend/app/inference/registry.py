"""Model registry: reads registry.json, loads each model once per process (thread-safe), reports health.
Adding/replacing a model version = edit registry.json (+ a new adapter class only for a new architecture)."""
import json
import logging
import threading
from pathlib import Path

from app.inference.base import InferenceError, ModelAdapter, ModelUnavailable
from app.inference.deepfake import DeepfakeAdapter
from app.inference.fake_type import FakeTypeAdapter
from app.inference.receipt import ReceiptAdapter

log = logging.getLogger("ewunet.models")

ADAPTERS = {"deepfake": DeepfakeAdapter, "receipt": ReceiptAdapter, "fake_type": FakeTypeAdapter}


class Registry:
    def __init__(self, config_path: Path | None = None, overrides: dict[str, ModelAdapter] | None = None):
        self._cfg = json.loads(Path(config_path).read_text()) if config_path and Path(config_path).exists() else {}
        self._base = Path(config_path).parent if config_path else Path(".")
        self._loaded: dict[str, ModelAdapter] = dict(overrides or {})  # tests inject stubs here
        self._errors: dict[str, str] = {}
        self._lock = threading.Lock()

    def _build(self, key: str) -> ModelAdapter:
        entry = self._cfg.get(key)
        if not entry or not entry.get("enabled", False):
            raise ModelUnavailable(f"The {key} model is not enabled on this server.")
        path = (self._base / entry["path"]).resolve()
        if not str(path).startswith(str(self._base.resolve())):
            raise ModelUnavailable("Invalid model path.")  # config must stay inside model_artifacts/
        options = dict(entry)
        if "backbone" in entry:  # shared frozen DINOv2 file, must also live inside model_artifacts/
            bb = (self._base / entry["backbone"]).resolve()
            if not str(bb).startswith(str(self._base.resolve())):
                raise ModelUnavailable("Invalid backbone path.")
            options["backbone_path"] = bb
        adapter = ADAPTERS[key](path, options)
        adapter.load()
        return adapter

    def get(self, key: str) -> ModelAdapter:
        if key in self._loaded:
            return self._loaded[key]
        with self._lock:
            if key in self._loaded:
                return self._loaded[key]
            try:
                self._loaded[key] = self._build(key)
                self._errors.pop(key, None)
            except InferenceError as e:
                self._errors[key] = e.message
                raise
            except Exception as e:  # noqa: BLE001
                log.exception("model %s failed to load", key)
                self._errors[key] = "load_failed"
                raise ModelUnavailable("The model failed to load.") from e
        return self._loaded[key]

    def status(self) -> dict:
        out = {}
        for key in ADAPTERS:
            enabled = bool(self._cfg.get(key, {}).get("enabled", False)) or key in self._loaded
            out[key] = {"enabled": enabled, "loaded": key in self._loaded,
                        "version": self._loaded[key].version if key in self._loaded else None,
                        "error": self._errors.get(key)}
        return out
