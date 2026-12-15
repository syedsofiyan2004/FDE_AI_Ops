from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import (
    AliasChoices,
    AnyHttpUrl,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

DEFAULT_OLLAMA_ALLOWED_HOSTS = ["localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"]
DEFAULT_JAEGER_ALLOWED_HOSTS = ["localhost", "127.0.0.1", "::1", "jaeger"]
APPLICATION_DB_ROLE = "aiops_runtime"
MODEL_NAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9./_:-]{0,199}$"
KNOWLEDGE_KEY_PATTERN = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$"
ModelName = Annotated[str, StringConstraints(pattern=MODEL_NAME_PATTERN)]
ModelDigest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
KnowledgeKey = Annotated[str, StringConstraints(pattern=KNOWLEDGE_KEY_PATTERN, max_length=100)]


def _is_allowed_local_url(url: AnyHttpUrl, allowed_hosts: list[str]) -> bool:
    host = (url.host or "").strip("[]").lower()
    return url.scheme == "http" and host in {
        allowed.strip("[]").lower() for allowed in allowed_hosts
    }


class Settings(BaseSettings):
    """Bootstrap configuration read from environment variables (or the repository `.env`).

    Runtime model defaults here are used to seed version 1 only. Once seeded, the active
    version in PostgreSQL supplies model settings for every execution.
    """

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        # The validation input includes the database password.
        hide_input_in_errors=True,
    )

    app_env: Literal["local", "test", "ci"] = "local"
    service_version: str = "0.1.0"

    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "aiops_hub"
    postgres_user: str = "aiops_hub"
    postgres_password: SecretStr | None = None
    postgres_app_password: SecretStr | None = None

    # Used only by the local regression harness; never exposed over HTTP.
    regression_run_id: str = ""
    regression_web_url: str = ""
    regression_jaeger_url: str = ""
    regression_api_url: str = ""

    auth_allowed_origins: list[str] = [
        "http://127.0.0.1:8080",
        "http://localhost:8080",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    auth_secure_cookies: bool = False

    ollama_base_url: AnyHttpUrl = AnyHttpUrl("http://localhost:11434")
    ollama_allowed_hosts: list[str] = Field(
        default_factory=lambda: list(DEFAULT_OLLAMA_ALLOWED_HOSTS), min_length=1
    )
    ollama_model: str = Field(default="qwen2.5:1.5b", min_length=1, max_length=200)
    model_deployment_mode: Literal["research", "customer"] = "research"
    customer_model_digests: dict[ModelName, ModelDigest] | None = None
    ollama_keep_alive: str = Field(default="10m", pattern=r"^-?\d+[smh]?$")
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    llm_max_output_tokens: int = Field(default=512, ge=1, le=4096)
    llm_timeout_seconds: float = Field(default=120.0, gt=0, le=600)
    bedrock_trial_enabled: bool = False
    bedrock_approved_profiles: tuple[ModelName, ...] = ()
    bedrock_model_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("AWS_BEARER_TOKEN_BEDROCK", "bedrock_model_api_key"),
        repr=False,
    )

    assistant_prompt_key: str = Field(
        default="business-policy-assistant", pattern=r"^[a-z0-9][a-z0-9-]*[a-z0-9]$", max_length=100
    )
    # Embeddings are always computed by local Ollama (ADR-034). The customer digest is required
    # in customer mode; the dimensions and prefixes describe the active embedding profile.
    knowledge_embedding_model: ModelName = "nomic-embed-text:latest"
    knowledge_embedding_digest: ModelDigest | None = None
    knowledge_embedding_dimensions: int = Field(default=768, ge=16, le=4000)
    knowledge_embedding_query_prefix: str = Field(default="search_query: ", max_length=64)
    knowledge_embedding_document_prefix: str = Field(default="search_document: ", max_length=64)
    knowledge_embedding_keep_alive: str = Field(default="30m", pattern=r"^-?\d+[smh]?$")
    knowledge_worker_poll_seconds: float = Field(default=2.0, gt=0, le=60)
    knowledge_worker_enabled: bool = True
    # Bedrock generation over a knowledge base is refused unless the operator lists the base and
    # the exact Bedrock target (its routing scope) and records the reference of the separate
    # approvals (ADR-038, ADR-041). All three default to empty.
    bedrock_knowledge_egress: tuple[KnowledgeKey, ...] = ()
    bedrock_knowledge_targets: tuple[ModelName, ...] = ()
    bedrock_knowledge_approval_reference: str = Field(default="", max_length=200)

    assistant_starts_per_minute: int = Field(default=20, ge=1, le=120)
    assistant_concurrent_requests: int = Field(default=2, ge=1, le=8)

    otel_service_name: str = "aiops-hub-api"
    otel_exporter_otlp_endpoint: AnyHttpUrl = AnyHttpUrl("http://localhost:4318")

    jaeger_query_url: AnyHttpUrl = AnyHttpUrl("http://localhost:16686")
    jaeger_allowed_hosts: list[str] = Field(
        default_factory=lambda: list(DEFAULT_JAEGER_ALLOWED_HOSTS), min_length=1
    )
    jaeger_query_timeout_seconds: float = Field(default=10.0, gt=0, le=60)

    cors_allowed_origins: list[str] = ["http://localhost:5173"]

    @field_validator("knowledge_embedding_digest", mode="before")
    @classmethod
    def _blank_digest_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _ollama_must_be_local(self) -> Self:
        if self.ollama_base_url.scheme != "http":
            raise ValueError("OLLAMA_BASE_URL must use http on a local host")
        if not _is_allowed_local_url(self.ollama_base_url, self.ollama_allowed_hosts):
            raise ValueError("OLLAMA_BASE_URL host is not in OLLAMA_ALLOWED_HOSTS")
        return self

    @model_validator(mode="after")
    def _jaeger_must_be_local(self) -> Self:
        if not _is_allowed_local_url(self.jaeger_query_url, self.jaeger_allowed_hosts):
            raise ValueError("JAEGER_QUERY_URL must use http on a host in JAEGER_ALLOWED_HOSTS")
        return self

    @property
    def database_url(self) -> URL:
        return self.database_url_for(self.postgres_db)

    def database_url_for(self, database: str) -> URL:
        if self.postgres_password is None:
            raise ValueError("POSTGRES_PASSWORD is required for migration and seed operations")
        return self._database_url(database, self.postgres_user, self.postgres_password)

    @property
    def application_database_url(self) -> URL:
        return self._database_url(self.postgres_db, APPLICATION_DB_ROLE, self.application_password)

    @property
    def application_password(self) -> SecretStr:
        password = self.postgres_app_password
        if password is None or not 24 <= len(password.get_secret_value()) <= 128:
            raise ValueError("POSTGRES_APP_PASSWORD must be between 24 and 128 characters")
        if self.postgres_password == password:
            raise ValueError("Migration and application database credentials must be distinct")
        return password

    def _database_url(self, database: str, user: str, password: SecretStr) -> URL:
        return URL.create(
            "postgresql+asyncpg",
            username=user,
            password=password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
        )

    @property
    def ollama_base_url_str(self) -> str:
        return str(self.ollama_base_url).rstrip("/")

    @property
    def jaeger_query_url_str(self) -> str:
        return str(self.jaeger_query_url).rstrip("/")

    @property
    def otlp_traces_endpoint(self) -> str:
        return f"{str(self.otel_exporter_otlp_endpoint).rstrip('/')}/v1/traces"


@lru_cache
def get_settings() -> Settings:
    return Settings()
