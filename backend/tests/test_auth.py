import re

from app.services import mailer
from tests.conftest import GOOD, register_and_login

API = "/api/v1"


def test_register_login_me_logout(client):
    h = register_and_login(client)
    me = client.get(f"{API}/users/me")
    assert me.status_code == 200 and me.json()["email"] == "a@example.com"
    assert "password" not in me.text
    assert client.post(f"{API}/auth/logout", headers=h).status_code == 204
    assert client.get(f"{API}/users/me").status_code == 401


def test_cookie_flags(client):
    client.post(f"{API}/auth/register", json={"email": "a@example.com", "password": GOOD})
    r = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": GOOD})
    c = r.headers["set-cookie"].lower()
    assert "httponly" in c and "samesite=lax" in c


def test_weak_password_rejected(client):
    for pw in ["short1", "alllettersnodigit", "1234567890", "aaaaaaaaaa1"]:
        r = client.post(f"{API}/auth/register", json={"email": "w@example.com", "password": pw})
        assert r.status_code == 422, pw


def test_no_account_enumeration_on_register_and_login(client):
    register_and_login(client)
    dup = client.post(f"{API}/auth/register", json={"email": "a@example.com", "password": GOOD})
    new = client.post(f"{API}/auth/register", json={"email": "b@example.com", "password": GOOD})
    assert dup.status_code == new.status_code == 202 and dup.json() == new.json()
    wrong = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Wrong-Pass-1234"})
    ghost = client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "Wrong-Pass-1234"})
    assert wrong.status_code == ghost.status_code == 401 and wrong.json() == ghost.json()


def test_login_lockout_after_repeated_failures(client):
    register_and_login(client)
    codes = [client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Bad-Pass-12345"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    # even the correct password is blocked during lockout
    assert client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": GOOD}).status_code == 429


def test_csrf_required_for_state_change(client):
    register_and_login(client)
    assert client.post(f"{API}/auth/logout").status_code == 403
    assert client.post(f"{API}/auth/logout", headers={"X-CSRF-Token": "forged"}).status_code == 403


def test_bad_origin_blocked(client):
    r = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": GOOD}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def _token_from_mail(kind: str) -> str:
    text = [m for m in mailer.outbox if kind in m["text"]][-1]["text"]
    return re.search(r"token=([\w-]+)", text).group(1)


def test_email_verification_single_use(client):
    register_and_login(client)
    tok = _token_from_mail("verify-email")
    assert client.post(f"{API}/auth/verify-email", json={"token": tok}).status_code == 204
    assert client.get(f"{API}/users/me").json()["email_verified"] is True
    assert client.post(f"{API}/auth/verify-email", json={"token": tok}).status_code == 400


def test_password_reset_flow_revokes_sessions(client):
    register_and_login(client)
    mailer.outbox.clear()
    r1 = client.post(f"{API}/auth/forgot-password", json={"email": "a@example.com"})
    r2 = client.post(f"{API}/auth/forgot-password", json={"email": "ghost@example.com"})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert len(mailer.outbox) == 1  # only the real account gets mail
    tok = _token_from_mail("reset-password")
    assert client.post(f"{API}/auth/reset-password", json={"token": tok, "password": "weak"}).status_code == 422
    assert client.post(f"{API}/auth/reset-password", json={"token": tok, "password": "Brand-New-Pass-77"}).status_code == 204
    assert client.get(f"{API}/users/me").status_code == 401  # old session revoked
    assert client.post(f"{API}/auth/reset-password", json={"token": tok, "password": "Another-Pass-88"}).status_code == 400
    assert client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Brand-New-Pass-77"}).status_code == 200


def test_change_password_and_delete_account(client):
    h = register_and_login(client)
    assert client.put(f"{API}/users/me/password", headers=h, json={"current_password": "nope-nope-1234", "new_password": "Fresh-Pass-4321"}).status_code == 403
    assert client.put(f"{API}/users/me/password", headers=h, json={"current_password": GOOD, "new_password": "Fresh-Pass-4321"}).status_code == 204
    assert client.request("DELETE", f"{API}/users/me", headers=h, json={"password": "wrong-wrong-123"}).status_code == 403
    assert client.get(f"{API}/users/me").status_code == 200  # wrong password deletes nothing
    assert client.request("DELETE", f"{API}/users/me", headers=h, json={"password": "Fresh-Pass-4321"}).status_code == 204
    assert client.get(f"{API}/users/me").status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "Fresh-Pass-4321"}).status_code == 401


def test_errors_are_safe_and_uniform(client):
    r = client.post(f"{API}/auth/login", json={"email": "not-an-email", "password": "x"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error" and "not-an-email" not in r.text
    assert "Server" not in r.text
    h = client.get(f"{API}/health")
    assert h.headers["x-content-type-options"] == "nosniff"


def test_admin_route_forbidden_for_normal_user(client):
    from app.api.deps import require_admin
    from app.main import create_app
    app = client.app
    from fastapi import Depends
    @app.get("/_t/admin")
    def _a(u=Depends(require_admin)): return {"ok": True}
    register_and_login(client)
    assert client.get("/_t/admin").status_code == 403


def test_password_change_revokes_other_sessions(client):
    from fastapi.testclient import TestClient
    from app.main import create_app
    h = register_and_login(client)
    other = TestClient(create_app(), base_url="http://localhost")
    assert other.post(f"{API}/auth/login", json={"email": "a@example.com", "password": GOOD}).status_code == 200
    assert other.get(f"{API}/users/me").status_code == 200
    assert client.put(f"{API}/users/me/password", headers=h, json={"current_password": GOOD, "new_password": "Fresh-Pass-4321"}).status_code == 204
    assert other.get(f"{API}/users/me").status_code == 401   # the other device was signed out
    assert client.get(f"{API}/users/me").status_code == 200  # the current one stays signed in


def test_password_change_attempts_are_rate_limited(client):
    h = register_and_login(client)
    codes = [client.put(f"{API}/users/me/password", headers=h, json={"current_password": "nope-nope-1234", "new_password": "Fresh-Pass-4321"}).status_code for _ in range(7)]
    assert codes[:5] == [403] * 5 and codes[5] == 429
