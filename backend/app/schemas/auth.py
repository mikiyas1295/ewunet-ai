from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)
    full_name: str = Field(default="", max_length=120)
    locale: str = Field(default="en", pattern="^(en|am)$")


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class ResetIn(TokenIn):
    password: str = Field(max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    full_name: str
    role: str
    locale: str
    email_verified: bool
    created_at: datetime
    mfa_enabled: bool = False


class LoginOut(BaseModel):
    user: UserOut
    csrf_token: str


class UserPatch(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    locale: str | None = Field(default=None, pattern="^(en|am)$")


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class MfaRequiredOut(BaseModel):
    mfa_required: bool = True
    mfa_token: str


class MfaLoginIn(BaseModel):
    mfa_token: str = Field(min_length=20, max_length=200)
    code: str = Field(min_length=1, max_length=32)
