import os
from pathlib import Path
from typing import List, Union
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BACKEND_DIR / ".env"

class Settings(BaseSettings):
    PROJECT_NAME: str = "ShopSphere API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Database (Supabase PostgreSQL connection string)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@db.supabase.co:5432/postgres"
    
    # Supabase Credentials
    SUPABASE_URL: str = "https://vozjpsxrjplvrcdvfhcf.supabase.co"
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = "default_secret_jwt"
    
    # Razorpay Payment Gateway
    RAZORPAY_KEY_ID: str = "rzp_test_mock_12345"
    RAZORPAY_KEY_SECRET: str = "mock_secret_key"
    RAZORPAY_WEBHOOK_SECRET: str = "webhook_secret_example"
    
    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    @property
    def cors_origins(self) -> List[str]:
        # Merge ALLOWED_ORIGINS and CORS_ORIGINS
        origins = list(set(self.ALLOWED_ORIGINS + self.CORS_ORIGINS))
        return origins

    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()
