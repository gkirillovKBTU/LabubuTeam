from pydantic import Field
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "pg-mcp-server"
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    DATABASE_URL: str = Field(..., env="DATABASE_URL")
    ALLOWED_TABLES: Optional[str] = Field(None, env="ALLOWED_TABLES")

    DEFAULT_ROW_LIMIT: int = 500
    ANALYST_ROW_LIMIT: int = 2000
    QUERY_TIMEOUT_SECONDS: int = 10

    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000"]
    ENVIRONMENT: str = "dev"
    WORKERS: int = 1

    class Config:
        env_file = ".env"


settings = Settings()