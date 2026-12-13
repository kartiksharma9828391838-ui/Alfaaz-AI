from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


LanguageStyle = Literal["hindi", "hinglish", "urdu"]


class ShayariRequest(BaseModel):
    mood: str = Field(..., min_length=1, max_length=60)
    keywords: str | None = Field(default=None, max_length=160)
    language_style: LanguageStyle = "hindi"


class ShayariResponse(BaseModel):
    shayari: str
    mood: str
    timestamp: datetime


class ErrorResponse(BaseModel):
    detail: str


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=200)


class SignupRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=4, max_length=200)
    contact: str = Field(..., min_length=6, max_length=50)
