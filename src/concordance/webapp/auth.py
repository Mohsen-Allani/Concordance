"""Authentication: OAuth2 password flow and JWT.

Session tokens are signed with SECRET_KEY, read from the environment. Passwords are
hashed with bcrypt, never stored in clear. Every /api route is protected by
`current_user`, except the login, the registration and the health check.
"""

import os
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select

from concordance import config
from concordance.db import User, new_session

ALGORITHM = "HS256"
MIN_SECRET_LENGTH = 16
BCRYPT_MAX_BYTES = 72       # limit of the algorithm: a longer password is cut
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")

router = APIRouter(prefix="/api/auth", tags=["auth"])


def token_minutes() -> int:
    return int(os.environ.get("TOKEN_MINUTES", "480"))


def _secret() -> str:
    secret = config.require_env("SECRET_KEY", "for example: openssl rand -hex 32")
    if len(secret) < MIN_SECRET_LENGTH:
        raise config.MissingConfigError(
            f"SECRET_KEY too short (minimum {MIN_SECRET_LENGTH} characters)")
    return secret


def _prepare(plain: str) -> bytes:
    return plain.encode("utf-8")[:BCRYPT_MAX_BYTES]


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(_prepare(plain), bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_prepare(plain), hashed.encode("ascii"))
    except ValueError:      # malformed hash in the database
        return False


# Checked when the e-mail is unknown, so that the response time does not reveal which
# accounts exist.
_DUMMY_HASH = hash_password("dummy-password")


def create_token(user: User) -> str:
    payload = {
        "sub": str(user.user_id),
        "email": user.email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=token_minutes()),
    }
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def current_user(token: str = Depends(oauth2_scheme)) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired session",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, _secret(), algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    with new_session() as session:
        user = session.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


def _profile(user: User) -> dict:
    return {"id": user.user_id, "name": user.name,
            "email": user.email, "role": user.role}


def _session(user: User) -> dict:
    """Response shared by the login and the registration: token and profile."""
    return {"access_token": create_token(user), "token_type": "bearer",
            "user": _profile(user)}


@router.post("/token")
def login(form: OAuth2PasswordRequestForm = Depends()):
    with new_session() as session:
        user = session.scalar(select(User).where(User.email == form.username))
    valid = verify_password(form.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid:
        raise HTTPException(401, "Wrong e-mail address or password")
    return _session(user)


class Registration(BaseModel):
    name: str
    email: str
    password: str


@router.post("/register", status_code=201)
def register(data: Registration):
    """Create an account from the web application. The role is always "user": nobody
    can choose a role from the web. Returns an open session, like /token."""
    # Local import: accounts imports this module.
    from concordance import accounts

    name, email = data.name.strip(), data.email.strip()
    if not name:
        raise HTTPException(422, "The name is required")
    if not EMAIL_RE.fullmatch(email):
        raise HTTPException(422, "Invalid e-mail address")
    try:
        user_id = accounts.create_user(name, email, data.password)
    except accounts.AccountError as exc:
        raise HTTPException(422, str(exc)) from None
    with new_session() as session:
        return _session(session.get(User, user_id))


@router.get("/me")
def me(user: User = Depends(current_user)):
    return _profile(user)
