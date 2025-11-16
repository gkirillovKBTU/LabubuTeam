from pydantic import BaseModel, Field
from typing import Optional, Dict, Any


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None


class User(BaseModel):
    username: str
    full_name: Optional[str] = None
    disabled: Optional[bool] = None


class ConvertRequest(BaseModel):
    nl: str = Field(..., min_length=3, max_length=2000)
    dialect: Optional[str] = None


class ConvertResponse(BaseModel):
    data: Optional[str]
    text: str
    meta: Dict[str, Any] = {}
