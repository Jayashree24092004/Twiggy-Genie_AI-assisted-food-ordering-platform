from decimal import Decimal
from pydantic import BaseModel, Field, field_validator

from app.core.security import SUPPORTED_DIETS


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    city: str | None = Field(default=None, max_length=120)
    address: str | None = None
    diet: str = Field(default="nonveg")
    allergens: list[str] = Field(default_factory=list)
    default_budget: Decimal | None = Field(default=None, ge=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in SUPPORTED_DIETS:
            raise ValueError(f"Unsupported diet '{v}'. Must be one of: {sorted(SUPPORTED_DIETS)}")
        return val


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    token: str
    token_type: str = "bearer"


class EvalTokenRequest(BaseModel):
    diet: str = Field(default="nonveg")
    allergens: list[str] = Field(default_factory=list)
    city: str | None = Field(default=None, max_length=120)
    budget: Decimal | None = Field(default=None, ge=0)
    address: str | None = None

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in SUPPORTED_DIETS:
            raise ValueError(f"Unsupported diet '{v}'. Must be one of: {sorted(SUPPORTED_DIETS)}")
        return val


class ProfileResponse(BaseModel):
    id: str
    email: str
    city: str | None
    address: str | None
    diet: str
    allergens: list[str]
    default_budget: Decimal | None


class ProfileUpdateRequest(BaseModel):
    city: str | None = Field(default=None, max_length=120)
    address: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: Decimal | None = Field(default=None, ge=0)

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, v: str | None) -> str | None:
        if v is None:
            return None
        val = v.strip().lower()
        if val not in SUPPORTED_DIETS:
            raise ValueError(f"Unsupported diet '{v}'. Must be one of: {sorted(SUPPORTED_DIETS)}")
        return val
