"""Authentication, profile, preferences, and processing history router."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProcessingHistory, User, UserPreferences
from app.schemas import (
    AuthTokenResponse,
    HistoryItemResponse,
    UserLoginRequest,
    UserPreferencesSchema,
    UserRegisterRequest,
    UserResponse,
)
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Auth & Account"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    prefs = UserPreferences(user_id=user.id)
    db.add(prefs)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_profile(user: User = Depends(get_current_user)):
    return UserResponse.model_validate(user)


@router.get("/preferences", response_model=UserPreferencesSchema)
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
    if not prefs:
        prefs = UserPreferences(user_id=user.id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return UserPreferencesSchema.model_validate(prefs)


@router.put("/preferences", response_model=UserPreferencesSchema)
def update_preferences(
    payload: UserPreferencesSchema,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
    if not prefs:
        prefs = UserPreferences(user_id=user.id)
        db.add(prefs)
    prefs.theme = payload.theme
    prefs.default_compression = payload.default_compression
    prefs.default_ocr_language = payload.default_ocr_language
    prefs.auto_delete_minutes = payload.auto_delete_minutes
    prefs.settings_json = payload.settings_json
    db.commit()
    db.refresh(prefs)
    return UserPreferencesSchema.model_validate(prefs)


@router.get("/history", response_model=List[HistoryItemResponse])
def get_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = (
        db.query(ProcessingHistory)
        .filter(ProcessingHistory.user_id == user.id)
        .order_by(ProcessingHistory.created_at.desc())
        .limit(50)
        .all()
    )
    return [HistoryItemResponse.model_validate(i) for i in items]

