from functools import cache
from typing import Literal

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

from gateway.logs import LogFormat


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The httpbin service of docker-compose.yml
    upstream_url: HttpUrl = HttpUrl("http://httpbin:8080")
    # Seconds. Read is per chunk, so a long stream is fine as long as its bytes keep coming
    upstream_connect_timeout: float = Field(default=3.0, gt=0)
    upstream_read_timeout: float = Field(default=10.0, gt=0)
    upstream_write_timeout: float = Field(default=5.0, gt=0)
    upstream_pool_timeout: float = Field(default=3.0, gt=0)
    upstream_max_connections: int = Field(default=100, ge=1)
    # /docs, /redoc and /openapi.json
    docs_enabled: bool = True
    host: str = "0.0.0.0"  # noqa: S104 - inside the container
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: LogFormat = "console"

    @property
    def upstream_base_url(self) -> str:
        return str(self.upstream_url).rstrip("/")


@cache
def get_settings() -> Settings:
    return Settings()
