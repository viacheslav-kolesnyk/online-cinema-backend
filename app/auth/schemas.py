import re
from pydantic import BaseModel, EmailStr, field_validator, ValidationInfo


class PasswordValidationMixin:
    @field_validator('password', 'new_password', check_fields=False)
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit.")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>_+-]", v):
            raise ValueError("Password must contain at least one special character.")
        return v


class UserRegisterSchema(BaseModel, PasswordValidationMixin):
    email: EmailStr
    password: str


class UserLoginSchema(BaseModel):
    email: EmailStr
    password: str


class TokenResponseSchema(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"


class RefreshTokenRequestSchema(BaseModel):
    refresh_token: str


class PasswordChangeSchema(BaseModel, PasswordValidationMixin):
    old_password: str
    new_password: str

    @field_validator('new_password')
    @classmethod
    def check_not_same(cls, v: str, info: ValidationInfo) -> str:
        if 'old_password' in info.data and v == info.data['old_password']:
            raise ValueError("New password cannot be identical to your old password.")
        return v


class RequestEmailSchema(BaseModel):
    email: EmailStr


class ResetPasswordSubmitSchema(BaseModel, PasswordValidationMixin):
    token: str
    new_password: str


class GroupAssignmentSchema(BaseModel):
    user_id: int
    group_name: str
