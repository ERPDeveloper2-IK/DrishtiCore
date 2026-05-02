"""DrishtiCore configuration — loaded from environment / .env."""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the DrishtiCore backend."""

    APP_NAME: str = "DrishtiCore"
    APP_VERSION: str = "0.1.0"

    # LLM
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API key")

    # SQL Server connection (read-only login)
    DB_SERVER: str = Field(default="", description="SQL Server host (or host,port)")
    DB_NAME: str = Field(default="", description="Database name")
    DB_USER: str = Field(default="drishticore_ro")
    DB_PASSWORD: str = Field(default="")
    DB_DRIVER: str = Field(default="ODBC Driver 18 for SQL Server")
    DB_ENCRYPT: str = Field(default="yes")
    DB_TRUST_CERT: str = Field(default="no")

    # Behaviour
    MAX_ROW_LIMIT: int = Field(default=10000, ge=1, le=1_000_000)

    # CORS
    CORS_ORIGINS: str = Field(default="http://localhost:5173")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @computed_field  # type: ignore[misc]
    @property
    def database_url(self) -> str:
        """SQLAlchemy connection string for SQL Server via pyodbc."""
        password = quote_plus(self.DB_PASSWORD)
        driver = quote_plus(self.DB_DRIVER)
        return (
            f"mssql+pyodbc://{self.DB_USER}:{password}"
            f"@{self.DB_SERVER}/{self.DB_NAME}"
            f"?driver={driver}"
            f"&Encrypt={self.DB_ENCRYPT}"
            f"&TrustServerCertificate={self.DB_TRUST_CERT}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
