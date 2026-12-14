
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from backend.database import get_db
from backend.models.models import User
from backend.schemas.auth_schema import LoginRequest
from backend.services.auth_service import authenticate_user
from backend.config import JWT_SECRET_KEY, JWT_ALGORITHM


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

security = HTTPBearer()


# =====================================================
# ADMIN LOGIN
# =====================================================

@router.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):

    result = authenticate_user(
        db,
        data.username,
        data.password
    )

    if not result:
        raise HTTPException(
            status_code=401,
            detail="Invalid Admin username or password"
        )

    return {
        "status": "success",
        "message": "Admin login successful",
        "data": result
    }


# =====================================================
# CURRENT ADMIN
# =====================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

        user_id = int(user_id)

    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Token expired or invalid"
        )

    user = db.get(User, user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="User not found or inactive"
        )

    if user.role != "Admin":
        raise HTTPException(
            status_code=403,
            detail="Only Admin access is allowed"
        )

    return user


# =====================================================
# ADMIN PERMISSION
# =====================================================

def admin_required(
    current_user: User = Depends(get_current_user)
):

    if current_user.role != "Admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


# =====================================================
# ADMIN PROFILE
# =====================================================

@router.get("/me")
def my_profile(
    current_user: User = Depends(admin_required)
):

    return {
        "user_id": current_user.user_id,
        "full_name": current_user.full_name,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role
    }
