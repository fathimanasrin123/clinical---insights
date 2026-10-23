#!/usr/bin/env python3
import argparse
import getpass
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from sqlalchemy import select
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Role, User

parser = argparse.ArgumentParser(description="Create a Clinical Insights user")
parser.add_argument("--email", required=True)
parser.add_argument("--name", required=True)
parser.add_argument("--role", choices=[r.value for r in Role], required=True)
args = parser.parse_args()
password = getpass.getpass("Password (10+ characters): ")
if len(password) < 10:
    raise SystemExit("Password is too short")
with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == args.email.lower())):
        raise SystemExit("User already exists")
    db.add(User(email=args.email.lower(), full_name=args.name, role=Role(args.role), password_hash=hash_password(password)))
    db.commit()
print("User created")

