import os
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List, Optional


def setup_logging(log_config_path: str, log_dir_path: str):
    import logging
    import logging.config
    import json

    if os.path.exists(log_config_path):
        try:
            with open(log_config_path, "r") as f:
                config = json.load(f)
                config["handlers"]["file"]["filename"] = os.path.join(log_dir_path, "app.log")
            logging.config.dictConfig(config)
        except Exception as e:
            print(f"Error in logging configuration: {e}")
            logging.basicConfig(level=logging.INFO)
    else:
        print("Path is not found\nFallback to basic logging configuration")
        logging.basicConfig(level=logging.INFO)


class Settings(BaseSettings):
    APP_NAME: str = "nl2sql-service"
    SECRET_KEY: str = Field(..., env="SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    RATE_LIMIT_REQUESTS: int = 60
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000"]

    DATABASE_URL: Optional[str] = "postgresql://myuser:mypassword@localhost:5432/mydatabase"
    NL_MODEL_ENDPOINT: Optional[str] = None

    LOG_CONFIG_PATH: str = os.path.join(os.path.dirname(__file__), "configs", "logconf.json")
    LOG_DIR_PATH: str = os.path.join(os.path.dirname(__file__), "logs")

    OPENAI_API_KEY: Optional[str] = None
    OPENAI_API_BASE: str = "https://api.openai.com"
    OPENAI_API_MODEL: str = "gpt-4"
    ENVIRONMENT: str = "dev"
    WORKERS: int = 1


    VLLM_MODEL: str = "Felladrin/Llama-68M-Chat-v1"

    class Config:
        env_file = ".env"


settings = Settings()