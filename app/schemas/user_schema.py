import re
from typing import Optional, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator


class LoginSchema(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserCreateSchema(BaseModel):
    username: str = Field(..., min_length=3, max_length=20, description="sAMAccountName único")
    givenName: str = Field(..., min_length=2, max_length=50)
    sn: str = Field(..., min_length=2, max_length=50)
    mail: EmailStr
    ou_dn: str = Field(..., min_length=5, description="DN de la Unidad Organizativa destino")
    initial_password: Optional[str] = Field(None, min_length=8, max_length=128)

    @field_validator('username')
    @classmethod
    def validate_sam_account_name(cls, v: str) -> str:
        if not re.match(r'^[a-zA-Z0-9._-]+$', v):
            raise ValueError('El username solo puede contener letras, números, puntos, guiones o guiones bajos.')
        return v.lower()


class PasswordResetSchema(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=128)
    must_change: bool = True

    @field_validator('new_password')
    @classmethod
    def validate_complexity(cls, v: str) -> str:
        if not re.search(r'[A-Z]', v) or not re.search(r'[a-z]', v) or not re.search(r'\d', v):
            raise ValueError('La contraseña debe incluir al menos una mayúscula, una minúscula y un número.')
        return v


class GroupMemberSchema(BaseModel):
    group_dn: str = Field(..., min_length=5)
    username: str = Field(..., min_length=2, max_length=20)
    action: Literal['add', 'remove'] = 'add'