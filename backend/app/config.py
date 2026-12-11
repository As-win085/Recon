from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Recon"
    app_env: str = "development"
    debug: bool = True

    # Security: JWT signing secret. MUST be overridden in production.
    secret_key: str = "recon-dev-secret-change-me"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = (
        "postgresql+asyncpg://recon_user:recon_dev_password@db:5432/recon"
    )
    supabase_database_url: str = ""

    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    llm_enabled: bool = False
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    embedding_batch_size: int = 64
    knowledge_base_path: str = "/app/knowledge_base"
    knowledge_chunk_size: int = 900
    knowledge_chunk_overlap: int = 150
    knowledge_default_top_k: int = 5
    knowledge_similarity_threshold: float = 0.30
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("debug", "llm_enabled", mode="before")
    @classmethod
    def parse_bool(cls, v):
        if isinstance(v, bool):
            return v
        return str(v).lower() in ("1", "true", "yes", "on")

    @field_validator("database_url", mode="before")
    @classmethod
    def sanitize_database_url(cls, v):
        return str(v).strip()

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


# Single shared settings instance for the whole application.
settings = Settings()
