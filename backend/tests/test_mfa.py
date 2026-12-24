import time

from app.security import totp
from tests.conftest import GOOD, register_and_login

API = "/api/v1"
EMAIL = "a@example.com"


def test_rfc6238_test_vector():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # RFC 6238 appendix B
    assert totp._hotp(secret, 59 // 30, 8) == "94287082"
    assert totp.verify(secret, "287082", now=59) == 1
    assert totp.verify(secret, "287082", now=59, last_step=1) is None  # replay refused
    assert totp.verify(secret, "000000", now=59) is None


def enable_mfa(client, h):
    s = client.post(f"{API}/users/me/mfa/setup", headers=h, json={"password": GOOD}).json()
    step = int(time.time() // 30)
    r = client.post(f"{API}/users/me/mfa/enable", headers=h, json={"code": totp._hotp(s["secret"], step)})
    assert r.status_code == 200, r.text
    return s["secret"], r.json()["recovery_codes"], step


def first_factor(client):
    r = client.post(f"{API}/auth/login", json={"email": EMAIL, "password": GOOD})
    assert r.status_code == 200 and r.json()["mfa_required"] is True
    assert client.get(f"{API}/users/me").status_code == 401  # password alone gives no session
    return r.json()["mfa_token"]


def test_setup_needs_password(client):
    h = register_and_login(client)
    assert client.post(f"{API}/users/me/mfa/setup", headers=h, json={"password": "wrong-wrong-123"}).status_code == 403


def test_login_requires_second_factor(client):
    h = register_and_login(client)
    secret, _, step = enable_mfa(client, h)
    assert client.get(f"{API}/users/me").json()["mfa_enabled"] is True
    client.post(f"{API}/auth/logout", headers=h)
    tok = first_factor(client)
    assert client.post(f"{API}/auth/login/mfa", json={"mfa_token": tok, "code": "000000"}).status_code == 401
    ok = client.post(f"{API}/auth/login/mfa", json={"mfa_token": tok, "code": totp._hotp(secret, step + 1)})
    assert ok.status_code == 200 and "csrf_token" in ok.json()
    assert client.get(f"{API}/users/me").status_code == 200
    again = client.post(f"{API}/auth/login/mfa", json={"mfa_token": tok, "code": totp._hotp(secret, step + 1)})
    assert again.status_code == 400  # the sign-in step is single use


def test_same_code_cannot_be_replayed(client):
    h = register_and_login(client)
    secret, _, step = enable_mfa(client, h)  # the code for `step` was used to enable
    client.post(f"{API}/auth/logout", headers=h)
    tok = first_factor(client)
    assert client.post(f"{API}/auth/login/mfa", json={"mfa_token": tok, "code": totp._hotp(secret, step)}).status_code == 401


def test_second_factor_guesses_are_limited(client):
    h = register_and_login(client)
    enable_mfa(client, h)
    client.post(f"{API}/auth/logout", headers=h)
    tok = first_factor(client)
    codes = [client.post(f"{API}/auth/login/mfa", json={"mfa_token": tok, "code": "000000"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_recovery_code_works_once(client):
    h = register_and_login(client)
    _, rec, _ = enable_mfa(client, h)
    client.post(f"{API}/auth/logout", headers=h)
    r = client.post(f"{API}/auth/login/mfa", json={"mfa_token": first_factor(client), "code": rec[0]})
    assert r.status_code == 200
    client.post(f"{API}/auth/logout", headers={"X-CSRF-Token": r.json()["csrf_token"]})
    assert client.post(f"{API}/auth/login/mfa", json={"mfa_token": first_factor(client), "code": rec[0]}).status_code == 401


def test_disable_needs_password_and_code(client):
    h = register_and_login(client)
    _, rec, _ = enable_mfa(client, h)
    url = f"{API}/users/me/mfa/disable"
    assert client.post(url, headers=h, json={"password": "wrong-wrong-123", "code": rec[0]}).status_code == 403
    assert client.post(url, headers=h, json={"password": GOOD, "code": "000000"}).status_code == 401
    assert client.get(f"{API}/users/me").json()["mfa_enabled"] is True
    assert client.post(url, headers=h, json={"password": GOOD, "code": rec[0]}).status_code == 204
    assert client.get(f"{API}/users/me").json()["mfa_enabled"] is False
