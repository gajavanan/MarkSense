from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, LoginResponse, UserProfileOut
from app.security import verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    clean_id = (payload.login_id or "").strip().lower()
    user = db.query(User).filter(func.lower(User.login_id) == clean_id).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid Login ID or Password")
    if not user.active:
        raise HTTPException(status_code=403, detail="Account suspended by Admin")

    user.last_active_at = datetime.now(timezone.utc)
    db.commit()

    token = create_access_token(user)
    return LoginResponse(
        access_token=token,
        user=UserProfileOut(
            id=user.id,
            login_id=user.login_id,
            name=user.name,
            role=user.role,
            batch=user.batch,
            subject=user.subject,
            class_level=user.class_level,
            bank_access=user.bank_access,
            active=user.active,
        ),
    )


@router.get("/me", response_model=UserProfileOut)
def me(current_user: User = Depends(get_current_user)):
    return UserProfileOut(
        id=current_user.id,
        login_id=current_user.login_id,
        name=current_user.name,
        role=current_user.role,
        batch=current_user.batch,
        subject=current_user.subject,
        class_level=current_user.class_level,
        bank_access=current_user.bank_access,
        active=current_user.active,
    )
