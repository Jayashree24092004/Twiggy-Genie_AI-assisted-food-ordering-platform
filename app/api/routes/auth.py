import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.entities import User
from app.schemas.auth import (
    EvalTokenRequest,
    LoginRequest,
    ProfileResponse,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter(tags=["auth"])


@router.post("/api/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        city=payload.city,
        address=payload.address,
        diet=payload.diet,
        allergens=[a.strip().lower() for a in payload.allergens if a.strip()],
        default_budget=payload.default_budget,
        is_eval=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(token=create_access_token(user.id))


@router.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return TokenResponse(token=create_access_token(user.id))


@router.get("/api/profile", response_model=ProfileResponse)
def read_profile(user: User = Depends(get_current_user)) -> ProfileResponse:
    return ProfileResponse(
        id=user.id,
        email=user.email,
        city=user.city,
        address=user.address,
        diet=user.diet,
        allergens=list(user.allergens or []),
        default_budget=user.default_budget,
    )


@router.patch("/api/profile", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    if payload.city is not None:
        user.city = payload.city
    if payload.address is not None:
        user.address = payload.address
    if payload.diet is not None:
        user.diet = payload.diet
    if payload.allergens is not None:
        user.allergens = [a.strip().lower() for a in payload.allergens if a.strip()]
    if payload.default_budget is not None:
        user.default_budget = payload.default_budget
    db.commit()
    db.refresh(user)
    return ProfileResponse(
        id=user.id,
        email=user.email,
        city=user.city,
        address=user.address,
        diet=user.diet,
        allergens=list(user.allergens or []),
        default_budget=user.default_budget,
    )


@router.post("/api/eval/token", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a fresh evaluation user and return a signed bearer token."""
    eval_email = f"eval-{uuid.uuid4()}@twiggy-genie.local"
    user = User(
        email=eval_email,
        password_hash=hash_password(uuid.uuid4().hex),
        city=payload.city,
        address=payload.address,
        diet=payload.diet,
        allergens=[a.strip().lower() for a in payload.allergens if a.strip()],
        default_budget=payload.budget,
        is_eval=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(token=create_access_token(user.id))
