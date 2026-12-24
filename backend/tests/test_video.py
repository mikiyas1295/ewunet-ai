import pytest

from app.inference import interpretation as I
from app.services.video_agg import FrameScore, aggregate
from tests.conftest import make_video, register_and_login

API = "/api/v1"
TB, TS = 0.4, 0.8


def F(scores):
    return [FrameScore(i, float(i), s) for i, s in enumerate(scores)]


def test_aggregate_clean_video():
    assert aggregate(F([0.1] * 20), TB, TS)["label"] == I.LIKELY_AUTHENTIC


def test_aggregate_mostly_fake_with_run():
    r = aggregate(F([0.9] * 8 + [0.1] * 12), TB, TS)
    assert r["label"] == I.LIKELY_MANIPULATED and r["summary"]["longest_flagged_run"] == 8
    assert r["summary"]["suspicious_timestamps"][0] == 0.0


def test_aggregate_short_manipulated_segment_in_long_clean_video_is_not_hidden_by_mean():
    sc = [0.1] * 55 + [0.95] * 5          # 5 s fake at the end of a 60 s video: mean ~0.17 would look clean
    r = aggregate(F(sc), TB, TS)
    assert r["label"] == I.SUSPICIOUS and r["summary"]["mean_score"] < 0.3
    assert r["summary"]["suspicious_timestamps"] == [55.0, 56.0, 57.0, 58.0, 59.0]


def test_aggregate_scattered_flags_without_run_is_not_manipulated():
    sc = ([0.9, 0.1, 0.1] * 7)[:20]
    assert aggregate(F(sc), TB, TS)["label"] == I.SUSPICIOUS  # share>=10% but no run of 3


def test_aggregate_skipped_frames_make_it_inconclusive():
    r = aggregate(F([None] * 8 + [0.9, 0.9]), TB, TS)
    assert r["label"] == I.INCONCLUSIVE and r["summary"]["frames_skipped_no_face"] == 8
    assert aggregate(F([0.9, 0.9]), TB, TS)["label"] == I.INCONCLUSIVE  # too few frames
    assert aggregate(F([None] * 5), TB, TS)["summary"]["frames_scored"] == 0


def up(c, h, data, name="clip.mp4", ctype="video/mp4"):
    return c.post(f"{API}/deepfake/video", headers=h, files={"file": (name, data, ctype)})


def test_video_end_to_end(client, tmp_path):
    h = register_and_login(client)
    r = up(client, h, make_video(tmp_path, [20] * 4 + [250] * 5))      # 4 s dark, 5 s bright
    assert r.status_code == 202, r.text
    a = client.get(f"{API}/deepfake/video/{r.json()['id']}").json()
    assert a["status"] == "completed" and a["kind"] == "video"
    assert a["frames_total"] == a["frames_done"] == 9 and len(a["frames"]) == 9
    p = a["prediction"]
    assert p["label"] == "likely_manipulated"
    assert p["details"]["suspicious_timestamps"][0] == pytest.approx(4.0, abs=0.2)
    assert any("sampled frames only" in n for n in a["notes"])
    assert a["frames"][0]["flagged"] is False and a["frames"][-1]["flagged"] is True
    # list view stays light (no frames) and is visible in history
    lst = client.get(f"{API}/analyses?kind=video").json()
    assert lst["total"] == 1 and lst["items"][0]["frames"] is None


def test_clean_video(client, tmp_path):
    h = register_and_login(client)
    aid = up(client, h, make_video(tmp_path, [20] * 6)).json()["id"]
    assert client.get(f"{API}/analyses/{aid}").json()["prediction"]["label"] == "likely_authentic"


def test_video_validation(client, tmp_path):
    h = register_and_login(client)
    assert up(client, h, b"MZ\x90\x00" * 100).status_code == 415                      # not a video
    assert up(client, h, b"\x00\x00\x00\x18ftypmp42" + b"junk" * 50).status_code == 422  # right header, unreadable
    assert up(client, h, b"").status_code == 422
    assert not [p for p in (tmp_path / "store").rglob("*") if p.is_file()]            # rejected files are not kept


def test_video_too_long_and_too_big(client, tmp_path, monkeypatch):
    from app.core.config import get_settings
    h = register_and_login(client)
    data = make_video(tmp_path, [20] * 6)
    monkeypatch.setattr(get_settings(), "max_video_seconds", 3)
    assert up(client, h, data).status_code == 422
    monkeypatch.setattr(get_settings(), "max_video_seconds", 60)
    monkeypatch.setattr(get_settings(), "max_video_bytes", 500)
    assert up(client, h, data).status_code == 413
    assert not [p for p in (tmp_path / "store").rglob("*") if p.is_file()]


def test_video_frame_cap(client, tmp_path, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "video_max_frames", 4)
    h = register_and_login(client)
    aid = up(client, h, make_video(tmp_path, [20] * 9)).json()["id"]
    assert client.get(f"{API}/analyses/{aid}").json()["frames_done"] == 4


def test_video_timeout_fails_cleanly(client, tmp_path, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "video_job_timeout_s", -1)
    h = register_and_login(client)
    aid = up(client, h, make_video(tmp_path, [20] * 4)).json()["id"]
    a = client.get(f"{API}/analyses/{aid}").json()
    assert a["status"] == "failed" and a["error_code"] == "timeout"


def test_delete_video_removes_file_and_frames_and_is_owner_only(client, tmp_path):
    ha = register_and_login(client, "a@example.com")
    aid = up(client, ha, make_video(tmp_path, [20] * 3)).json()["id"]
    client.post(f"{API}/auth/logout", headers=ha)
    hb = register_and_login(client, "b@example.com")
    assert client.get(f"{API}/deepfake/video/{aid}").status_code == 404
    assert client.delete(f"{API}/analyses/{aid}", headers=hb).status_code == 404
    client.post(f"{API}/auth/logout", headers=hb)
    ha = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Sturdy-Pass-2026"}).json()["csrf_token"]
    assert client.delete(f"{API}/analyses/{aid}", headers={"X-CSRF-Token": ha}).status_code == 204
    assert not [p for p in (tmp_path / "store").rglob("*") if p.is_file()]
    from app.core import db as dbm
    from app.models import VideoFrameResult
    with dbm._SessionLocal() as s:
        assert s.query(VideoFrameResult).count() == 0


def test_image_endpoint_not_usable_for_video_and_vice_versa(client, tmp_path):
    h = register_and_login(client)
    assert client.post(f"{API}/deepfake/image", headers=h, files={"file": ("a.mp4", make_video(tmp_path, [20] * 2), "video/mp4")}).status_code == 415
    from tests.conftest import png_bytes
    assert up(client, h, png_bytes()).status_code == 415


def test_recovery_marks_interrupted_and_requeues(client):
    from app.core import db as dbm
    from app.models import Analysis, AnalysisKind, AnalysisStatus, User
    from app.workers.jobs import recover_interrupted
    register_and_login(client)
    with dbm._SessionLocal() as s:
        uid = s.query(User).first().id
        a = Analysis(user_id=uid, kind=AnalysisKind.video, status=AnalysisStatus.processing)
        s.add(a); s.commit(); aid = a.id
    assert recover_interrupted() == 1
    with dbm._SessionLocal() as s:
        a = s.get(Analysis, aid)
        assert a.status == AnalysisStatus.failed and a.error_code == "interrupted"
