from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "LinguaVault API"
    app_env: str = "development"
    frontend_origin: str = "http://localhost:3000"
    data_dir: Path = BASE_DIR / "data"
    storage_dir: Path = BASE_DIR / "storage"
    storage_backend: str = "local"
    s3_bucket: str = ""
    s3_region: str = ""
    s3_prefix: str = ""
    s3_endpoint_url: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'linguavault.db').as_posix()}"
    gemini_api_key: str = ""
    groq_api_key: str = ""
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_generation_model: str = "gemini-2.5-flash"
    groq_model: str = "llama-3.3-70b-versatile"
    generation_primary_provider: str = "gemini"
    generation_fallback_provider: str = "groq"
    retrieval_backend: str = "auto"
    jwt_secret_key: str = "linguavault-dev-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7
    demo_user_email: str = "demo@linguavault.local"
    demo_user_password: str = "demo12345"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
