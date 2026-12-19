from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_active_user, get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.entities import User
from app.schemas.api import TokenOut, UserLogin, UserOut, UserPreferencesUpdate, UserRegister

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role="analyst",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(subject=user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token(subject=user.email)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.patch("/preferences", response_model=UserOut)
def update_preferences(
    prefs: UserPreferencesUpdate,
    user: User = Depends(get_active_user),
    db: Session = Depends(get_db),
):
    if prefs.theme_preference in ("dark", "light"):
        user.theme_preference = prefs.theme_preference
    if prefs.default_exchange in ("NSE", "BSE", "NASDAQ", "NYSE"):
        user.default_exchange = prefs.default_exchange
    if prefs.movement_threshold_pct is not None:
        user.movement_threshold_pct = prefs.movement_threshold_pct
    if prefs.volume_multiplier_threshold is not None:
        user.volume_multiplier_threshold = prefs.volume_multiplier_threshold
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
