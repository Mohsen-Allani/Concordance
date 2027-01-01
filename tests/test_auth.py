"""Accounts, passwords and session tokens."""

import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
import pytest

from concordance import accounts, config
from concordance.webapp import auth as auth_module

from .conftest import USER_EMAIL, USER_PASSWORD


def test_hash_and_check():
    h = auth_module.hash_password("password123")
    assert h != "password123" and h.startswith("$2")
    assert auth_module.verify_password("password123", h)
    assert not auth_module.verify_password("other", h)


def test_long_password_with_accents():
    """bcrypt reads 72 bytes at most: no error, and the check stays stable."""
    password = "é" * 60            # 120 bytes in UTF-8
    assert auth_module.verify_password(password, auth_module.hash_password(password))


def test_hash_made_with_other_settings_is_accepted():
    older = bcrypt.hashpw(b"older-password", bcrypt.gensalt(rounds=4)).decode()
    assert auth_module.verify_password("older-password", older)


def test_malformed_hash_is_refused_without_an_exception():
    assert auth_module.verify_password("x", "not-a-hash") is False


def test_login_and_profile(client, auth):
    r = client.get("/api/auth/me", headers=auth)
    assert r.status_code == 200 and r.json()["email"] == USER_EMAIL


def test_wrong_password(client, auth):
    r = client.post("/api/auth/token", data={"username": USER_EMAIL, "password": "wrong"})
    assert r.status_code == 401


def test_unknown_account(client, db):
    r = client.post("/api/auth/token", data={"username": "nobody@example.com", "password": "x"})
    assert r.status_code == 401


def _token(secret, **lifetime):
    return jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(**lifetime)},
                      secret, algorithm="HS256")


def test_expired_token(client, auth):
    token = _token(os.environ["SECRET_KEY"], minutes=-1)
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_token_signed_with_another_key(client, auth):
    token = _token("another-key-0123456789abcdef-0123456789", hours=1)
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_short_secret_is_refused(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "short")
    with pytest.raises(config.MissingConfigError):
        auth_module._secret()


def test_missing_secret_is_refused(monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    with pytest.raises(config.MissingConfigError):
        auth_module._secret()


def test_create_account(db):
    assert accounts.create_user("A B", "a@example.com", USER_PASSWORD) >= 1
    with pytest.raises(accounts.AccountError, match="already exists"):
        accounts.create_user("A B", "a@example.com", USER_PASSWORD)
    with pytest.raises(accounts.AccountError, match="too short"):
        accounts.create_user("C D", "c@example.com", "short")


# ------------------------------------------------- registration from the web

def test_registration_opens_a_session(client):
    r = client.post("/api/auth/register", json={
        "name": "New User", "email": "new@example.com", "password": "password123"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["user"]["role"] == "user"
    me = client.get("/api/auth/me",
                    headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "new@example.com"
    # the new account can then log in normally
    r = client.post("/api/auth/token", data={"username": "new@example.com",
                                             "password": "password123"})
    assert r.status_code == 200


@pytest.mark.parametrize("body, fragment", [
    ({"name": "X", "email": "not-an-email", "password": "password123"}, "e-mail"),
    ({"name": "  ", "email": "x@example.com", "password": "password123"}, "name"),
    ({"name": "X", "email": "x@example.com", "password": "short"}, "too short"),
    ({"name": "X", "email": USER_EMAIL, "password": "password123"}, "already exists"),
])
def test_registration_refused(client, auth, body, fragment):
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 422
    assert fragment in r.json()["detail"]


def test_registration_cannot_choose_the_role(client):
    r = client.post("/api/auth/register", json={
        "name": "X", "email": "x@example.com", "password": "password123", "role": "admin"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "user"
