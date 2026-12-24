from datetime import datetime, timedelta, timezone

from tests.conftest import GOOD, make_video, png_bytes, register_and_login

API = "/api/v1"


def make_analysis(c, h, color=(250, 250, 250), kind="image"):
    if kind == "receipt":
        r = c.post(f"{API}/receipts/analyze", headers=h, data={"provider": "cbe"}, files={"file": ("secret-receipt.png", png_bytes(color), "image/png")})
    else:
        r = c.post(f"{API}/deepfake/image", headers=h, files={"file": ("me.png", png_bytes(color), "image/png")})
    return r.json()["id"]


def test_pdf_report_owner_only_and_not_leaky(client):
    h = register_and_login(client)
    aid = make_analysis(client, h, kind="receipt")
    r = client.get(f"{API}/analyses/{aid}/report")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert len(r.content) < 200_000  # no embedded upload
    client.post(f"{API}/auth/logout", headers=h)
    register_and_login(client, "b@example.com")
    assert client.get(f"{API}/analyses/{aid}/report").status_code == 404


def test_pdf_contains_required_text(client):
    import io
    from pypdf import PdfReader
    h = register_and_login(client)
    aid = make_analysis(client, h, kind="receipt")
    pdf = client.get(f"{API}/analyses/{aid}/report").content
    text = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(pdf)).pages)
    for must in ("Receipt visual-tampering analysis", "Commercial Bank of Ethiopia", "Not a probability",
                 "does not establish whether money was actually transferred", "not absolute proof", "not included in this report"):
        assert must in text, must


def test_report_not_ready_for_failed_analysis(client):
    from app.inference.registry import Registry
    from app.services import runtime
    runtime.set_registry(Registry())
    h = register_and_login(client)
    aid = make_analysis(client, h)
    assert client.get(f"{API}/analyses/{aid}/report").status_code == 409
    assert client.post(f"{API}/analyses/{aid}/share", headers=h).status_code == 409


def test_share_link_is_verdict_only_expires_and_revokes(client):
    h = register_and_login(client)
    aid = make_analysis(client, h, kind="receipt")
    s = client.post(f"{API}/analyses/{aid}/share", headers=h, json={"expires_hours": 1})
    assert s.status_code == 201
    tok = s.json()["token"]
    anon = client.__class__(client.app, base_url="http://localhost")   # separate cookie jar = anonymous visitor
    pub = anon.get(f"{API}/public/reports/{tok}")
    assert pub.status_code == 200
    body = pub.text
    for secret in ("secret-receipt", "a@example.com", aid, "cbe", "score", "provider", "file"):
        assert secret not in body.replace("limitations", "").replace("disclaimer", ""), secret
    assert pub.json()["label"] == "suspicious_indicators_detected" and pub.headers["x-robots-tag"].startswith("noindex")
    assert anon.get(f"{API}/public/reports/not-a-real-token").status_code == 404
    # expiry
    from app.core import db as dbm
    from app.models import Report
    with dbm._SessionLocal() as db:
        r = db.query(Report).one(); r.share_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1); db.commit()
    assert anon.get(f"{API}/public/reports/{tok}").status_code == 404
    # revoke
    tok2 = client.post(f"{API}/analyses/{aid}/share", headers=h).json()["token"]
    assert anon.get(f"{API}/public/reports/{tok2}").status_code == 200
    assert client.delete(f"{API}/analyses/{aid}/share", headers=h).status_code == 204
    assert anon.get(f"{API}/public/reports/{tok2}").status_code == 404


def test_share_dies_with_analysis_and_token_not_stored_plain(client):
    h = register_and_login(client)
    aid = make_analysis(client, h)
    tok = client.post(f"{API}/analyses/{aid}/share", headers=h).json()["token"]
    from app.core import db as dbm
    from app.models import Report
    with dbm._SessionLocal() as db:
        assert db.query(Report).one().share_token_hash != tok
    client.delete(f"{API}/analyses/{aid}", headers=h)
    assert client.get(f"{API}/public/reports/{tok}").status_code == 404


def test_share_requires_ownership(client):
    ha = register_and_login(client, "a@example.com")
    aid = make_analysis(client, ha)
    client.post(f"{API}/auth/logout", headers=ha)
    hb = register_and_login(client, "b@example.com")
    assert client.post(f"{API}/analyses/{aid}/share", headers=hb).status_code == 404
    assert client.post(f"{API}/analyses/{aid}/feedback", headers=hb, json={"says_incorrect": True}).status_code == 404


def test_feedback_is_upserted_and_never_changes_result(client):
    h = register_and_login(client)
    aid = make_analysis(client, h)
    before = client.get(f"{API}/analyses/{aid}").json()["prediction"]["label"]
    for flag in (True, False):
        assert client.post(f"{API}/analyses/{aid}/feedback", headers=h, json={"says_incorrect": flag, "comment": "x"}).status_code == 204
    from app.core import db as dbm
    from app.models import Feedback
    with dbm._SessionLocal() as db:
        assert db.query(Feedback).count() == 1
    assert client.get(f"{API}/analyses/{aid}").json()["prediction"]["label"] == before
    assert client.post(f"{API}/analyses/{aid}/feedback", headers=h, json={"says_incorrect": True, "comment": "x" * 2000}).status_code == 422


def test_preferences_stats_and_retention(client, tmp_path):
    h = register_and_login(client)
    assert client.get(f"{API}/users/me/preferences").json() == {"notify_email": True, "retention_days": 30}
    assert client.put(f"{API}/users/me/preferences", headers=h, json={"notify_email": False, "retention_days": 0}).status_code == 422
    assert client.put(f"{API}/users/me/preferences", headers=h, json={"notify_email": False, "retention_days": 7}).status_code == 200
    make_analysis(client, h); make_analysis(client, h, (5, 5, 5)); make_analysis(client, h, kind="receipt")
    st = client.get(f"{API}/users/me/stats").json()
    assert st["total"] == 3 and st["by_kind"] == {"image": 2, "receipt": 1}
    assert st["by_label"]["likely_manipulated"] == 1 and st["by_label"]["likely_authentic"] == 1
    from app.services.retention import purge_expired
    assert purge_expired() == 0
    assert purge_expired(datetime.now(timezone.utc) + timedelta(days=8)) == 3
    assert not [p for p in (tmp_path / "store").rglob("*") if p.is_file()]
    assert client.get(f"{API}/users/me/stats").json()["total"] == 3      # results stay after file purge


def make_admin(client, email="boss@example.com"):
    from scripts.create_admin import create_admin
    create_admin(email, GOOD)
    r = client.post(f"{API}/auth/login", json={"email": email, "password": GOOD})
    return {"X-CSRF-Token": r.json()["csrf_token"]}


def test_admin_endpoints_forbidden_for_users_and_anonymous(client):
    paths = ["dashboard", "users", "system-health", "logs", "rate-limits", "failures"]
    for p in paths:
        assert client.get(f"{API}/admin/{p}").status_code == 401
    register_and_login(client)
    for p in paths:
        assert client.get(f"{API}/admin/{p}").status_code == 403, p


def test_admin_overview_has_real_numbers_and_no_user_content(client):
    h = register_and_login(client, "u@example.com")
    make_analysis(client, h, kind="receipt")
    client.post(f"{API}/auth/logout", headers=h)
    ah = make_admin(client)
    d = client.get(f"{API}/admin/dashboard").json()
    assert d["users"]["total"] == 2 and d["analyses"]["total"] == 1 and d["analyses"]["by_kind"] == {"receipt": 1}
    users = client.get(f"{API}/admin/users?q=u@").json()
    assert users["total"] == 1 and users["items"][0]["analyses"] == 1
    health = client.get(f"{API}/admin/system-health").json()
    assert health["database"] is True and set(health["models"]) == {"deepfake", "receipt", "fake_type"}
    everything = " ".join(client.get(f"{API}/admin/{p}").text for p in ["dashboard", "users", "logs", "failures", "system-health"])
    assert "secret" not in everything and ".png" not in everything
    assert client.get(f"{API}/admin/logs?action=login").json()["total"] >= 1
    rl = client.get(f"{API}/admin/rate-limits").json()
    assert rl["policy"]["login_max_failures"] == 5 and "u@example.com" not in str(rl)


def test_admin_user_management_audited_and_protected(client):
    register_and_login(client, "u@example.com")
    uid = client.get(f"{API}/users/me").json()["id"]
    client.post(f"{API}/auth/logout", headers={"X-CSRF-Token": client.get(f"{API}/auth/csrf").json()["csrf_token"]})
    ah = make_admin(client)
    me = client.get(f"{API}/users/me").json()["id"]
    assert client.patch(f"{API}/admin/users/{me}", headers=ah, json={"is_active": False}).status_code == 409      # not self
    assert client.patch(f"{API}/admin/users/{uid}", headers={"X-CSRF-Token": "bad"}, json={"is_active": False}).status_code == 403  # CSRF
    assert client.patch(f"{API}/admin/users/{uid}", headers=ah, json={"is_active": False}).status_code == 200
    assert client.post(f"{API}/auth/login", json={"email": "u@example.com", "password": GOOD}).status_code == 401
    logs = client.get(f"{API}/admin/logs?action=admin_user_changed").json()["items"]
    assert logs and logs[0]["meta"] == {"is_active": False}


def test_privilege_escalation_blocked(client):
    h = register_and_login(client)
    uid = client.get(f"{API}/users/me").json()["id"]
    assert client.patch(f"{API}/users/me", headers=h, json={"role": "admin"}).status_code in (200, 422)
    assert client.get(f"{API}/users/me").json()["role"] == "user"
    assert client.patch(f"{API}/admin/users/{uid}", headers=h, json={"role": "admin"}).status_code == 403
