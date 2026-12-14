
from getpass import getpass

from backend.database import SessionLocal
from backend.models.models import User
from backend.security import hash_password


def setup_admin():

    db = SessionLocal()

    try:
        username = input("Enter Admin Username: ").strip()
        full_name = input("Enter Admin Name: ").strip()
        email = input("Enter Admin Email: ").strip()

        password = getpass("Enter Admin Password: ")
        confirm_password = getpass("Confirm Admin Password: ")

        if not username or not full_name or not email:
            print("All fields are required.")
            return

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        existing_admin = db.query(User).filter(
            (User.username == username) |
            (User.email == email)
        ).first()

        if existing_admin:
            print("Username or email already exists.")
            return

        admin = User(
            full_name=full_name,
            username=username,
            email=email,
            password_hash=hash_password(password),
            role="Admin",
            is_active=True
        )

        db.add(admin)
        db.commit()

        print("\nAdmin account created successfully!")

    except Exception as e:
        db.rollback()
        print("Error:", str(e))

    finally:
        db.close()


if __name__ == "__main__":
    setup_admin()
