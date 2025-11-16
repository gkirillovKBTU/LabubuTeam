from datetime import datetime, timedelta
from typing import Optional
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, HTTPBearer

from config import settings
from schemas import TokenData, User

security_scheme = HTTPBearer()

_fake_users = {
    "alice": {"username": "alice", "full_name": "Alice Reader", "password": "secret1", "role": "reader"},
    "bob":   {"username": "bob",   "full_name": "Bob Analyst",   "password": "secret2", "role": "analyst"},
    "carol": {"username": "carol", "full_name": "Carol Admin",  "password": "secret3", "role": "admin"},
}


def authenticate_user(username: str, password: str) -> Optional[dict]:
    u = _fake_users.get(username)
    if not u:
        return None
    # NOTE: plaintext password used only for demo. Use hashed passwords in real systems.
    if password != u.get("password"):
        return None
    return u


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


async def get_current_user(token: str = Depends(security_scheme)) -> User:
    credentials_exception = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token.credentials, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username, role=role)
    except JWTError:
        raise credentials_exception
    u = _fake_users.get(token_data.username)
    if u is None:
        raise credentials_exception
    return User(username=u["username"], full_name=u.get("full_name"), role=u.get("role"))