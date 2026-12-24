"""Private file storage. Keys are random server-side names; user input never reaches a filesystem path."""
import os
import re
import secrets
from pathlib import Path

from app.core.config import get_settings

_KEY = re.compile(r"^[0-9a-f]{32}$")


class LocalStorage:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or get_settings().storage_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass

    def _path(self, key: str) -> Path:
        if not _KEY.match(key):
            raise ValueError("invalid storage key")
        return self.root / key[:2] / key

    def save(self, data: bytes) -> str:
        key = secrets.token_hex(16)
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "xb") as f:  # exclusive create: never overwrite
            f.write(data)
        return key

    def path(self, key: str) -> Path:
        return self._path(key)

    def open_new(self):
        """Returns (key, path) for a new empty file; used for streamed uploads."""
        key = secrets.token_hex(16)
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        return key, p

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


_storage: LocalStorage | None = None


def get_storage() -> LocalStorage:
    global _storage
    if _storage is None:
        _storage = LocalStorage()
    return _storage


def set_storage(s: LocalStorage | None) -> None:
    global _storage
    _storage = s
