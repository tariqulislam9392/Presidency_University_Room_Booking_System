
import re
from getpass import getpass

from app.database import SessionLocal
from app.models.user import User
from app.core.security import hash_password


def create_admin():
    print("\n=== Create Admin Account ===")

    full_name = input("Admin name: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if len(full_name) < 2:
        print("Error: Name must contain at least 2 characters.")
        return

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    if len(password) < 8:
        print("Error: Password must be at least 8 characters.")
        return

    if not re.search(r"[A-Z]", password):
        print("Error: Password needs an uppercase letter.")
        return

    if not re.search(r"[a-z]", password):
        print("Error: Password needs a lowercase letter.")
        return

    if not re.search(r"[0-9]", password):
        print("Error: Password needs a number.")
        return

    if not re.search(r"[^A-Za-z0-9]", password):
        print("Error: Password needs a special character.")
        return

    db = SessionLocal()

    try:
        existing_user = db.query(User).filter(User.email == email).first()

        if existing_user:
            print("Error: This email is already registered.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")
        print(f"Admin email: {email}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
