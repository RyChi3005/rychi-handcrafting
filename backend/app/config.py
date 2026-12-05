from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://rychi:rychi-dev@127.0.0.1:55432/rychi"
    media_dir: Path = Path("/data/media")
    models_dir: Path = Path("/data/models")

    immich_url: str | None = None
    immich_api_key: str | None = None
    immich_album: str = "Charms"
    immich_poll_seconds: int = 900

    llama_swap_url: str | None = None
    llama_swap_model: str | None = None
    llama_swap_vision_model: str | None = None
    llama_swap_api_key: str | None = None
    llama_swap_timeout_ms: int = 120000
    # Reasoning models (gemma4, qwen3...) can spend all of max_tokens thinking and return an
    # empty answer; this asks the chat template to skip thinking.
    llama_swap_disable_thinking: bool = True

    admin_token: str | None = None
    client_revalidate_url: str | None = None
    revalidate_token: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
