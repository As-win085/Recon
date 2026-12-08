from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Recon"
    app_env: str = "development"
    debug: bool = True
    database_url: str = (
        "postgresql+asyncpg://recon_user:recon_dev_password@db:5432/recon"
    )
    supabase_database_url: str = (
        "postgresql://postgres.bbiyeqdasvhadagufuqv:[YOUR-DATABASE-PASSWORD]@aws-1-ap-south-1.pooler.supabase.com:5432/postgres"
    )
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    embedding_batch_size: int = 64
    knowledge_base_path: str = "/app/knowledge_base"
    knowledge_chunk_size: int = 900
    knowledge_chunk_overlap: int = 150
    knowledge_default_top_k: int = 5
    knowledge_similarity_threshold: float = 0.30
    cors_origins: str = (
        "http://localhost:5173,http://localhost:3000"
    )
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]