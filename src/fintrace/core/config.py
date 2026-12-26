from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # Application
    app_env: str = "development"
    log_level: str = "INFO"

    # Financial document sources
    source_request_timeout: int = 30
    source_max_retries: int = 3

    # Supabase
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "financial-document"

    # PostgreSQL
    database_url: str | None = None

    # Embeddings
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    embedding_device: str = "cpu"
    embedding_batch_size: int = 4

    #Reranker
    reranker_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    reranker_batch_size: int = 4
    
    # LLM
    llm_provider: str = "openrouter"
    llm_model: str = "openrouter/free"
    llm_api_key: str | None = None
    llm_base_url: str = "https://openrouter.ai/api/v1"

    llm_timeout: float = 60.0
    llm_temperature: float = 0.0
    llm_max_tokens: int = 4096

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "fintrace_chunks"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""

    return Settings()