import io

from tests.conftest import GOOD, png_bytes, register_and_login

API = "/api/v1"


def upload_image(c, h, data=None, name="photo.png", ctype="image/png"):
    return c.post(f"{API}/deepfake/image", headers=h, files={"file": (name, data if data is not None else png_bytes(), ctype)})


def test_image_flow_and_pagination(client):
    h = register_and_login(client)
    r = upload_image(client, h)
    assert r.status_code == 202, r.text
    aid = r.json()["id"]
    a = client.get(f"{API}/analyses/{aid}").json()
    assert a["status"] == "completed" and a["prediction"]["label"] == "likely_authentic"
    assert "not a probability" in a["prediction"]["score_note"] and a["disclaimer"].startswith("Ewunet AI provides")
    bright = upload_image(client, h, png_bytes((250, 250, 250)))
    assert client.get(f"{API}/analyses/{bright.json()['id']}").json()["prediction"]["label"] == "likely_manipulated"
    page = client.get(f"{API}/analyses?page_size=1").json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert client.get(f"{API}/analyses?kind=receipt").json()["total"] == 0
    assert client.get(f"{API}/analyses?q=photo").json()["total"] == 2


def test_receipt_requires_provider_and_states_limitation(client):
    h = register_and_login(client)
    files = {"file": ("r.png", png_bytes((250, 250, 250)), "image/png")}
    assert client.post(f"{API}/receipts/analyze", headers=h, files=files).status_code == 422
    assert client.post(f"{API}/receipts/analyze", headers=h, files=files, data={"provider": "dashen"}).status_code == 422
    r = client.post(f"{API}/receipts/analyze", headers=h, files=files, data={"provider": "telebirr"})
    assert r.status_code == 202
    a = client.get(f"{API}/analyses/{r.json()['id']}").json()
    assert a["provider"] == "telebirr" and a["prediction"]["label"] == "suspicious_indicators_detected"
    assert any("does not establish whether money" in n for n in a["notes"])


def test_requires_login_and_csrf(client):
    assert client.post(f"{API}/deepfake/image", files={"file": ("a.png", png_bytes(), "image/png")}).status_code == 401
    register_and_login(client)
    assert client.post(f"{API}/deepfake/image", files={"file": ("a.png", png_bytes(), "image/png")}).status_code == 403


def test_invalid_uploads_rejected(client):
    h = register_and_login(client)
    assert upload_image(client, h, b"MZ\x90\x00 not an image", "evil.png").status_code == 415
    assert upload_image(client, h, b"\x89PNG\r\n\x1a\n" + b"garbage" * 20, "bad.png").status_code == 422
    assert upload_image(client, h, b"", "empty.png").status_code == 422
    assert upload_image(client, h, png_bytes(size=(16, 16))).status_code == 422          # too small
    assert upload_image(client, h, b"<script>alert(1)</script>", "x.html", "text/html").status_code == 415
    assert client.get(f"{API}/analyses").json()["total"] == 0                           # nothing was stored


def test_oversize_and_pixel_bomb(client, monkeypatch):
    from app.core.config import get_settings
    h = register_and_login(client)
    s = get_settings()
    monkeypatch.setattr(s, "max_image_bytes", 1000)
    assert upload_image(client, h, png_bytes(size=(512, 512)) + b"0" * 2000).status_code == 413
    monkeypatch.setattr(s, "max_image_bytes", 10_000_000)
    monkeypatch.setattr(s, "max_image_pixels", 1000)
    assert upload_image(client, h).status_code == 413


def test_path_traversal_filename_is_harmless(client, tmp_path):
    h = register_and_login(client)
    r = upload_image(client, h, name="../../etc/passwd\x00.png")
    assert r.status_code == 202
    assert "/" not in r.json()["original_name"] and r.json()["original_name"].startswith("passwd")
    assert not (tmp_path.parent / "etc").exists()


def test_cross_user_access_is_404_everywhere(client):
    ha = register_and_login(client, "a@example.com")
    aid = upload_image(client, ha).json()["id"]
    client.post(f"{API}/auth/logout", headers=ha)
    hb = register_and_login(client, "b@example.com")
    assert client.get(f"{API}/analyses/{aid}").status_code == 404
    assert client.delete(f"{API}/analyses/{aid}", headers=hb).status_code == 404
    assert client.get(f"{API}/analyses").json()["total"] == 0
    client.post(f"{API}/auth/logout", headers=hb)
    register_and_login_again = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Sturdy-Pass-2026"})
    assert client.get(f"{API}/analyses/{aid}").status_code == 200  # owner still has it


def test_delete_removes_file_from_disk_and_hides_record(client, tmp_path):
    h = register_and_login(client)
    aid = upload_image(client, h).json()["id"]
    files = [p for p in (tmp_path / "store").rglob("*") if p.is_file()]
    assert len(files) == 1
    assert client.delete(f"{API}/analyses/{aid}", headers=h).status_code == 204
    assert [p for p in (tmp_path / "store").rglob("*") if p.is_file()] == []
    assert client.get(f"{API}/analyses/{aid}").status_code == 404
    assert client.get(f"{API}/analyses").json()["total"] == 0


def test_model_unavailable_fails_gracefully(client):
    from app.inference.registry import Registry
    from app.services import runtime
    runtime.set_registry(Registry())           # nothing enabled
    h = register_and_login(client)
    aid = upload_image(client, h).json()["id"]
    a = client.get(f"{API}/analyses/{aid}").json()
    assert a["status"] == "failed" and a["error_code"] == "model_unavailable" and a["prediction"] is None


def test_upload_rate_limit(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "upload_rate_per_hour", 2)
    h = register_and_login(client)
    codes = [upload_image(client, h).status_code for _ in range(3)]
    assert codes == [202, 202, 429]


def test_account_deletion_purges_files(client, tmp_path):
    h = register_and_login(client)
    upload_image(client, h)
    assert len([p for p in (tmp_path / "store").rglob("*") if p.is_file()]) == 1
    assert client.request("DELETE", f"{API}/users/me", headers=h, json={"password": GOOD}).status_code == 204
    assert [p for p in (tmp_path / "store").rglob("*") if p.is_file()] == []


def test_face_gate_returns_inconclusive_without_running_model(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "face_gate", True)
    h = register_and_login(client)
    a = client.get(f"{API}/analyses/{upload_image(client, h).json()['id']}").json()   # plain colour image: no face
    assert a["prediction"]["label"] == "inconclusive" and a["prediction"]["score"] is None
    assert a["prediction"]["details"]["reason"] == "no_face_detected"


def test_fake_type_runs_only_on_manipulated_and_failures_do_not_break_analysis(client):
    from app.inference import interpretation as I
    from app.inference.base import InferenceError, ModelAdapter, Result
    from app.inference.registry import Registry
    from app.services import runtime
    from tests.conftest import StubDeepfake, StubReceipt

    calls = []

    class StubType(ModelAdapter):
        key, version = "fake_type", "stub-type"
        def load(self): pass
        def predict(self, img):
            calls.append(1)
            return Result("full", 0.9, None, self.key, self.version, details={"probabilities": {"face_swap": .05, "partial": .05, "full": .9}})

    class NoFace(StubType):
        def predict(self, img): raise InferenceError("no_face_for_type", "x")

    h = register_and_login(client)
    runtime.set_registry(Registry(overrides={"deepfake": StubDeepfake(), "receipt": StubReceipt(), "fake_type": StubType()}))
    dark = upload_image(client, h, png_bytes((5, 5, 5))).json()["id"]
    assert calls == []                                                      # authentic -> Model 3 not run
    bright = client.get(f"{API}/analyses/{upload_image(client, h, png_bytes((250, 250, 250))).json()['id']}").json()
    d = bright["prediction"]["details"]
    assert len(calls) == 1 and d["fake_type_label"] == "full" and d["fake_type"]["probabilities"]["full"] == 0.9
    runtime.set_registry(Registry(overrides={"deepfake": StubDeepfake(), "receipt": StubReceipt(), "fake_type": NoFace()}))
    b2 = client.get(f"{API}/analyses/{upload_image(client, h, png_bytes((250, 250, 250))).json()['id']}").json()
    assert b2["status"] == "completed" and b2["prediction"]["label"] == "likely_manipulated"
    assert b2["prediction"]["details"]["fake_type_status"] == "no_face_for_type" and "fake_type_label" not in b2["prediction"]["details"]
    runtime.set_registry(Registry(overrides={"deepfake": StubDeepfake(), "receipt": StubReceipt()}))   # Model 3 off
    b3 = client.get(f"{API}/analyses/{upload_image(client, h, png_bytes((250, 250, 250))).json()['id']}").json()
    assert b3["status"] == "completed" and b3["prediction"]["details"]["fake_type_status"] == "model_unavailable"
