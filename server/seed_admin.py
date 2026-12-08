#!/usr/bin/env python3
import os
import sys
import argparse
from datetime import datetime
from core.time_utils import utcnow
from core.database import SessionLocal
from core.security import get_password_hash
from models.user import User

def main():
    parser = argparse.ArgumentParser(description="Manage Pantau Server user accounts")
    parser.add_argument("--username", required=True, help="Target username")
    parser.add_argument("--password", required=False, default="", help="New password (or set PANTAU_ADMIN_PASSWORD / stdin)")
    parser.add_argument("--role", default="master_admin", choices=["master_admin", "operator", "viewer"])
    args = parser.parse_args()

    password = args.password or os.environ.get("PANTAU_ADMIN_PASSWORD", "")
    if not password and not sys.stdin.isatty():
        password = sys.stdin.read().rstrip("\r\n")
    if not password:
        parser.error("Password is required via --password, PANTAU_ADMIN_PASSWORD, or stdin")

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == args.username).first()
        hashed = get_password_hash(password)
        now = utcnow()
        if user:
            user.password_hash = hashed
            user.role = args.role
            user.is_active = 1
            user.password_changed_at = now
            print(f"[OK] Account '{args.username}' updated with new password.")
        else:
            new_user = User(
                username=args.username,
                password_hash=hashed,
                role=args.role,
                is_active=1,
                password_changed_at=now,
            )
            db.add(new_user)
            print(f"[OK] New account '{args.username}' (role={args.role}) created.")
        db.commit()
    finally:
        db.close()

if __name__ == "__main__":
    main()
