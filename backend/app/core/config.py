from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Bootstrap configuration read from environment variables (or the repository `.env`).

    Values here are needed before the database is reachable. Settings that customer IT admins
    change at runtime will live in the database (implementation phase 3), not here.
    """

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_env: Literal["local", "test", "ci"] = "local"
    service_version: str = "0.1.0"

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "aiops_hub"
    postgres_user: str = "aiops_hub"
    postgres_password: SecretStr

    ollama_base_url: AnyHttpUrl = AnyHttpUrl("http://localhost:11434")
    ollama_model: str = Field(default="qwen2.5:1.5b", min_length=1, max_length=200)
    ollama_keep_alive: str = Field(default="10m", pattern=r"^-?\d+[smh]?$")
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    llm_max_output_tokens: int = Field(default=512, ge=1, le=4096)
    llm_timeout_seconds: float = Field(default=120.0, gt=0, le=600)

    assistant_prompt_key: str = Field(
        default="employee-it-support", pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$", max_length=100
    )

    otel_service_name: str = "aiops-hub-api"
    otel_exporter_otlp_endpoint: AnyHttpUrl = AnyHttpUrl("http://localhost:4318")
    otel_capture_message_content: bool = False

    cors_allowed_origins: list[str] = ["http://localhost:5173"]

    @property
    def database_url(self) -> URL:
        return self.database_url_for(self.postgres_db)

    def database_url_for(self, database: str) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
        )

    @property
    def ollama_base_url_str(self) -> str:
        return str(self.ollama_base_url).rstrip("/")

    @property
    def otlp_traces_endpoint(self) -> str:
        return f"{str(self.otel_exporter_otlp_endpoint).rstrip('/')}/v1/traces"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
