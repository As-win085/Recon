from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Recon"
    app_env: str = "development"
    debug: bool = True
    database_url: str = (
        "postgresql+asyncpg://recon_user:recon_dev_password@localhost:5432/recon"
    )
    openai_api_key: str | None = None
    openai_model: str = "gpt-4.1-mini"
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