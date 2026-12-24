"""Common contract for every model adapter. The API/workers only know this interface."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class InferenceError(Exception):
    """Safe to show to the user: `code` is stable, `message` contains no file content."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


class ModelUnavailable(InferenceError):
    def __init__(self, message: str = "This model is not installed on the server."):
        super().__init__("model_unavailable", message)


@dataclass
class Result:
    label: str                      # one of interpretation.LABELS
    score: float | None             # raw model score (not a calibrated probability)
    threshold: float | None
    model_key: str
    model_version: str
    details: dict[str, Any] = field(default_factory=dict)
    artifacts: dict[str, Any] = field(default_factory=dict)  # in-memory only (e.g. heatmap) -> rendered then discarded


class ModelAdapter(ABC):
    key: str
    version: str = "unknown"

    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def predict(self, image_rgb) -> Result:
        """image_rgb: HxWx3 uint8 numpy array (already decoded and validated)."""

    def info(self) -> dict:
        return {"key": self.key, "version": self.version}
