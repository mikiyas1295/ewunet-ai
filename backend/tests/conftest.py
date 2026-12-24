import os

os.environ["EWUNET_ENV"] = "test"
os.environ["EWUNET_SECRET_KEY"] = "unit-test-secret-key-not-for-production"
os.environ["EWUNET_JOB_BACKEND"] = "sync"
os.environ["EWUNET_FACE_GATE"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app.core import db as dbm
from app.main import create_app
from app.security.core import limiter
from app.services import mailer


@pytest.fixture()
def client(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    dbm.Base.metadata.create_all(eng)
    dbm._engine, dbm._SessionLocal = eng, sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    limiter._hits.clear()
    mailer.outbox.clear()
    from app.inference.registry import Registry
    from app.services import runtime, storage
    storage.set_storage(storage.LocalStorage(tmp_path / "store"))
    runtime.set_registry(Registry(overrides={"deepfake": StubDeepfake(), "receipt": StubReceipt()}))
    with TestClient(create_app(), base_url="http://localhost") as c:
        yield c


GOOD = "Sturdy-Pass-2026"


def register_and_login(c, email="a@example.com", password=GOOD):
    assert c.post("/api/v1/auth/register", json={"email": email, "password": password}).status_code == 202
    r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"X-CSRF-Token": r.json()["csrf_token"]}


from app.inference import interpretation as I
from app.inference.base import ModelAdapter, Result


class StubDeepfake(ModelAdapter):
    """TEST DOUBLE ONLY. Deterministic: bright images -> manipulated. Never used outside the test suite."""
    key, version = "deepfake", "stub-test"
    def load(self): pass
    def predict(self, img):
        s = float(img.mean() / 255)
        return Result(I.deepfake_label(s, 0.4, 0.8), s, 0.8, self.key, self.version)


class StubReceipt(ModelAdapter):
    key, version = "receipt", "stub-test"
    def load(self): pass
    def predict(self, img):
        s = float(img.mean() / 255)
        return Result(I.R_INDICATORS if s > .5 else I.R_NONE, s, .5, self.key, self.version, details={"regions": []})


def png_bytes(color=(10, 10, 10), size=(128, 128)):
    import io
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, "PNG"); return b.getvalue()


def make_video(tmp_path, levels, fps=10, size=(160, 120), name="v.mp4", fourcc="mp4v"):
    """Writes a synthetic video: one second per entry in `levels`, each a flat grey of that brightness."""
    import cv2
    import numpy as np
    p = tmp_path / name
    w = cv2.VideoWriter(str(p), cv2.VideoWriter_fourcc(*fourcc), fps, size)
    assert w.isOpened()
    for lv in levels:
        for _ in range(fps):
            w.write(np.full((size[1], size[0], 3), lv, np.uint8))
    w.release()
    return p.read_bytes()
