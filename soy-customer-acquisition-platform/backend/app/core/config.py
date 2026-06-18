from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings


def find_env_file() -> Path:
    explicit = Path.cwd() / ".env"
    source_path = Path(__file__).resolve()
    candidates = [
        explicit,
        Path.cwd().parent / ".env",
        source_path.parents[2] / ".env",
        source_path.parents[3] / ".env",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


class Settings(BaseSettings):
    app_name: str = "SoyMaster AI V1"
    environment: str = "local"
    secret_key: str = "change-me-soymaster-local-secret"
    database_url: str = "postgresql+psycopg2://soymaster:soymaster@postgres:5432/soymaster"
    redis_url: str = "redis://redis:6379/0"
    cors_origins: str = "http://localhost,http://localhost:3000"
    cookie_name: str = "soymaster_token"
    access_token_minutes: int = 60 * 24
    default_admin_username: str = "admin"
    default_admin_password: str = "admin123"
    ai_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model_name: str = "gpt-4o-mini"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    model_name: str = "gpt-4o-mini"
    search_provider: str = "qianfan"
    search_api_key: str = ""
    search_api_endpoint: str = ""

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_ai_api_key(self) -> str:
        return self.ai_api_key or self.openai_api_key

    @property
    def effective_ai_base_url(self) -> str:
        if self.ai_api_key:
            return self.ai_base_url or "https://api.openai.com/v1"
        if self.openai_api_key:
            return self.openai_base_url or "https://api.openai.com/v1"
        return self.ai_base_url or self.openai_base_url

    @property
    def effective_ai_model_name(self) -> str:
        if self.ai_api_key:
            return self.ai_model_name or "gpt-4o-mini"
        if self.openai_api_key:
            return self.model_name or "gpt-4o-mini"
        return self.ai_model_name or self.model_name


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=find_env_file())
