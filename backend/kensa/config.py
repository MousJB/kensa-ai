"""Application settings, loaded from environment variables (prefix ``KENSA_``).

Everything external is optional. With no environment variables set, Kensa runs
fully offline: SQLite storage, in-memory vector search, the deterministic
extractive demo generator and the local char n-gram embedder.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProviderName = Literal["none", "openai_compatible", "anthropic"]
EmbeddingProviderName = Literal["local_hashing", "openai_compatible"]
VectorStoreName = Literal["memory", "pgvector"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="KENSA_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./data/kensa.db"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    log_level: str = "INFO"
    log_prompts: bool = False
    # Directory with the statically exported dashboard (frontend `out/`). When set, the API serves it at /
    # so one container hosts the whole demo. Unset in the default two-service setup.
    static_dir: str | None = None

    # Cost / abuse safeguards
    max_upload_bytes: int = Field(default=2_000_000, ge=1_000, le=50_000_000)
    max_questions_per_run: int = Field(default=500, ge=1, le=10_000)
    max_pipelines_per_run: int = Field(default=4, ge=1, le=8)
    max_concurrent_runs: int = Field(default=1, ge=1, le=8)
    # False on the public demo so visitors cannot delete the stored benchmark runs.
    allow_delete: bool = True
    max_external_calls_per_run: int = Field(default=100, ge=0, le=10_000)

    # Optional LLM provider (never used unless a run explicitly opts in)
    llm_provider: LLMProviderName = "none"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_timeout_s: float = Field(default=60.0, gt=0, le=600)
    llm_input_price_per_mtok: float | None = Field(default=None, ge=0)
    llm_output_price_per_mtok: float | None = Field(default=None, ge=0)

    # Optional embedding provider
    embedding_provider: EmbeddingProviderName = "local_hashing"
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: SecretStr | None = None
    embedding_model: str | None = None

    vector_store: VectorStoreName = "memory"

    # Optional Langfuse tracing (standard Langfuse env var names, no prefix)
    langfuse_public_key: str | None = Field(default=None, validation_alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: SecretStr | None = Field(
        default=None, validation_alias="LANGFUSE_SECRET_KEY"
    )
    langfuse_host: str | None = Field(default=None, validation_alias="LANGFUSE_HOST")

    @field_validator("database_url")
    @classmethod
    def _check_db_url(cls, v: str) -> str:
        if not v.startswith(("sqlite", "postgresql")):
            raise ValueError("KENSA_DATABASE_URL must be a sqlite:// or postgresql:// URL")
        return v

    @field_validator("llm_base_url", "embedding_base_url", "langfuse_host")
    @classmethod
    def _check_http_url(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v.rstrip("/") if v else v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    def llm_status(self) -> tuple[bool, str]:
        """Return (available, reason) for the optional LLM provider."""
        if self.llm_provider == "none":
            return False, "No LLM provider configured (KENSA_LLM_PROVIDER=none)."
        if not self.llm_model:
            return False, "KENSA_LLM_MODEL is not set."
        if self.llm_provider == "anthropic" and not self.llm_api_key:
            return False, "KENSA_LLM_API_KEY is not set."
        if self.llm_provider == "openai_compatible" and not self.llm_api_key:
            # Local OpenAI-compatible servers (Ollama, vLLM) often need no key.
            return True, f"Configured without API key at {self.llm_base_url} (local server?)."
        return True, f"{self.llm_provider} model {self.llm_model} configured."

    def embedding_status(self) -> tuple[bool, str]:
        if self.embedding_provider == "local_hashing":
            return True, "Local deterministic char n-gram embedder (not a neural model)."
        if not self.embedding_model:
            return False, "KENSA_EMBEDDING_MODEL is not set."
        return True, f"OpenAI-compatible embeddings ({self.embedding_model}) configured."

    def langfuse_status(self) -> tuple[bool, str]:
        if not (self.langfuse_public_key and self.langfuse_secret_key):
            return False, "LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set."
        try:
            import langfuse  # noqa: F401
        except ImportError:
            return False, "Keys set but the 'langfuse' package is not installed (pip install '.[observability]')."
        return True, f"Langfuse tracing enabled ({self.langfuse_host or 'default host'})."


@lru_cache
def get_settings() -> Settings:
    return Settings()
