
# from sqlalchemy.orm import Session

# from backend.models.models import User
# from backend.security import (
#     verify_password,
#     hash_password,
#     create_access_token
# )


# def authenticate_user(db: Session, username: str, password: str):

#     user = db.query(User).filter(
#         User.username == username
#     ).first()

#     if not user:
#         return None

#     if not user.is_active:
#         return None

#     if not verify_password(password, user.password_hash):
#         return None

#     token = create_access_token(
#         user_id=user.user_id,
#         role=user.role
#     )

#     return {
#         "access_token": token,
#         "token_type": "bearer",
#         "user_id": user.user_id,
#         "full_name": user.full_name,
#         "username": user.username,
#         "role": user.role
#     }


# def create_employee(db: Session, employee_data):

#     # Validate designation
#     allowed_designations = [
#         "Sales Manager",
#         "Sales Executive",
#         "Data Entry Operator"
#     ]

#     if employee_data.designation not in allowed_designations:
#         raise ValueError("Invalid employee designation.")

#     # Check duplicate username or email
#     existing_user = db.query(User).filter(
#         (User.username == employee_data.username) |
#         (User.email == employee_data.email)
#     ).first()

#     if existing_user:
#         raise ValueError("Username or email already exists.")

#     new_user = User(
#         full_name=employee_data.full_name,
#         username=employee_data.username,
#         email=employee_data.email,
#         password_hash=hash_password(employee_data.password),
#         role="Employee",
#         designation=employee_data.designation,
#         is_active=True
#     )

#     try:
#         db.add(new_user)
#         db.commit()
#         db.refresh(new_user)
#         return new_user

#     except Exception:
#         db.rollback()
#         raise



from sqlalchemy.orm import Session

from backend.models.models import User

from backend.security import (
    verify_password,
    create_access_token
)


def authenticate_user(
    db: Session,
    username: str,
    password: str
):

    user = db.query(User).filter(
        User.username == username
    ).first()

    if not user:
        return None

    if not user.is_active:
        return None

    # Only Admin can login
    if user.role != "Admin":
        return None

    if not verify_password(
        password,
        user.password_hash
    ):
        return None

    token = create_access_token(
        user_id=user.user_id,
        role=user.role
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user_id": user.user_id,
        "full_name": user.full_name,
        "username": user.username,
        "role": user.role
    }
