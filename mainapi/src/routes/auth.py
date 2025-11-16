from fastapi import APIRouter, Depends, HTTPException, status, Form
from fastapi.security import OAuth2PasswordRequestForm, HTTPBearer, HTTPAuthorizationCredentials


from src.service.auth import authenticate_user, create_access_token
from src.helpers.schemas import Token
from src.mcp.client import MCPClient

router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()


@router.post("/authenticate", response_model=Token)
async def login(username: str = Form(...), password: str = Form(...), mcp_server: MCPClient = Depends()) -> Token:
    token = mcp_server.authorize(username, password)
    return {"access_token": token, "token_type": "bearer"}
