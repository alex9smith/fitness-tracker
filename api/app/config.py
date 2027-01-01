from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Empty values count as unset, because Compose passes missing variables as empty strings.
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str

    # Set both of these when the app is behind Cloudflare Access, or dev_user_email when it isn't.
    access_team_domain: str | None = None
    access_aud: str | None = None
    dev_user_email: str | None = None

    # Comma separated. Only needed when the frontend is served from somewhere else, such as Vite's dev server.
    cors_origins: str = ""

    # The built frontend.
    frontend_dir: str | None = None

    # Encrypts the Garmin keys in the database.
    secret_key: str = Field(min_length=32)
    sync_interval_minutes: int = Field(default=30, ge=5)

    garmin_api_url: str = "https://personal.connectapi.garmin.com"

    # Finds addresses. Any Photon server.
    places_url: str = "https://photon.komoot.io"

    # Plans routes. Any Valhalla server.
    routing_url: str = "https://valhalla1.openstreetmap.de"

    # Any MapLibre style.
    map_style_url: str = "https://tiles.openfreemap.org/styles/liberty"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
