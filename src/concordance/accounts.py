"""User accounts.

Two ways to create an account, both through `create_user`:
- from the web application (POST /api/auth/register), always with the role "user";
- from the command line with `concordance create-user`, where the role is a choice.
"""

from sqlalchemy import select

from concordance.db import User, new_session
from concordance.webapp.auth import hash_password

MIN_PASSWORD_LENGTH = 8


class AccountError(ValueError):
    """The account was refused; the message is meant for the person creating it."""


def create_user(name: str, email: str, password: str, role: str = "user") -> int:
    """Create an account and return its id. The password is hashed with bcrypt
    before it is written, never stored in clear."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AccountError(
            f"Password too short ({MIN_PASSWORD_LENGTH} characters minimum).")
    with new_session() as session, session.begin():
        if session.scalar(select(User).where(User.email == email)):
            raise AccountError(f"An account already exists for {email}.")
        user = User(name=name, email=email, role=role,
                    password_hash=hash_password(password))
        session.add(user)
        session.flush()
        return user.user_id
