import argparse
import getpass
from sqlalchemy import select
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Role, User


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("create-user", nargs="?")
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


if __name__ == "__main__":
    main()

