"""Configuration for the AI Service, loaded from the environment.

No provider keys, model names, or URLs are hard-coded. If an AI provider is
required and not configured at runtime, the provider factory raises a clear
AI provider-not-configured error instead of inventing behavior.
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    jwt_secret: str = Field(default="justicechain-dev-jwt-secret-change-me", alias="JWT_SECRET")

    vault_service_url: str = Field(default="", alias="VAULT_SERVICE_URL")

    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")

    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_collection: str = Field(default="legal_documents", alias="QDRANT_COLLECTION")

    embedding_provider: str = Field(default="", alias="AI_EMBEDDING_PROVIDER")
    llm_provider: str = Field(default="", alias="AI_LLM_PROVIDER")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_embedding_model: str = Field(default="", alias="AI_EMBEDDING_MODEL")
    openai_llm_model: str = Field(default="", alias="AI_LLM_MODEL")
    openai_base_url: str = Field(default="", alias="AI_OPENAI_BASE_URL")

    chunk_size: int = Field(default=1500, alias="AI_CHUNK_SIZE")
    chunk_overlap: int = Field(default=150, alias="AI_CHUNK_OVERLAP")
    embedding_dimensions: int = Field(default=1536, alias="AI_EMBEDDING_DIMENSIONS")
    top_k: int = Field(default=5, alias="AI_TOP_K")
    similarity_threshold: float = Field(default=0.0, alias="AI_SIMILARITY_THRESHOLD")
    request_timeout_seconds: float = Field(default=60.0, alias="AI_REQUEST_TIMEOUT_SECONDS")

    @property
    def embedding_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_embedding_model)

    @property
    def llm_configured(self) -> bool:
        return bool(self.openai_api_key and self.openai_llm_model)


def get_ai_settings() -> AISettings:
    return AISettings()
