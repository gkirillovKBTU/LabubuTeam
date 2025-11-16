from pydantic import BaseModel
from typing import Optional, List, Any, Dict

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None

class User(BaseModel):
    username: str
    full_name: Optional[str]
    role: str

class QueryRequest(BaseModel):
    sql: str
    params: Optional[List[Any]] = None

class QueryResponse(BaseModel):
    rows: List[Dict[str, Any]]
    rowcount: int
    meta: Dict[str, Any] = {}