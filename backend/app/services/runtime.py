"""Process-wide singletons (model registry). Tests replace the registry with stubs."""
from app.core.config import get_settings
from app.inference.registry import Registry

_registry: Registry | None = None


def get_registry() -> Registry:
    global _registry
    if _registry is None:
        _registry = Registry(get_settings().model_registry)
    return _registry


def set_registry(r: Registry | None) -> None:
    global _registry
    _registry = r
