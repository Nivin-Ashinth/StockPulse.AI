from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPreferencesUpdate(BaseModel):
    theme_preference: Optional[str] = None
    default_exchange: Optional[str] = None
    movement_threshold_pct: Optional[float] = Field(default=None, ge=0.5, le=25.0)
    volume_multiplier_threshold: Optional[float] = Field(default=None, ge=1.1, le=20.0)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    theme_preference: str
    default_exchange: str
    movement_threshold_pct: float
    volume_multiplier_threshold: float

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class InvestigationCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    period: str = Field(default="1D")


class WatchlistAdd(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    notes: Optional[str] = None


class AlertCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    alert_type: str = Field(pattern="^(pct_move|volume_spike|significant_news)$")
    threshold_value: float = Field(gt=0)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class CompareRequest(BaseModel):
    investigation_ids: List[int] = Field(min_length=2, max_length=5)
