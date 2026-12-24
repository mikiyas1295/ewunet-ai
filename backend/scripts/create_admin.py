"""Create (or promote) an administrator.  Usage:  python -m scripts.create_admin you@domain.com
The password is read from the EWUNET_ADMIN_PASSWORD env var or prompted; it is never taken from argv."""
import getpass
import os
import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.core import db as dbm
from app.models import Role, User, UserPreference
from app.security.core import hash_password, password_problems


def create_admin(email: str, password: str) -> User:
    email = email.lower()
    problems = password_problems(password, email)
    if problems:
        raise SystemExit("Weak password: " + "; ".join(problems))
    db = dbm._SessionLocal()
    try:
        u = db.scalar(select(User).where(User.email == email))
        if u:
            u.role, u.is_active, u.password_hash = Role.admin, True, hash_password(password)
        else:
            u = User(email=email, password_hash=hash_password(password), role=Role.admin, preferences=UserPreference())
            db.add(u)
        u.email_verified_at = u.email_verified_at or datetime.now(timezone.utc)
        db.commit()
        return u
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    dbm.init_engine()
    pw = os.environ.get("EWUNET_ADMIN_PASSWORD") or getpass.getpass("Admin password: ")
    create_admin(sys.argv[1], pw)
    print("Administrator ready:", sys.argv[1])
