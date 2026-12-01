from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    database_url: str
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173"
    seed_simulation: bool = True      # create the 5-second demo sensor on startup
    sampler_enabled: bool = True      # run the simulation sampler loop
    mqtt_broker_url: str | None = None  # e.g. mqtt://localhost:1883 (unset = no MQTT)

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore",
    )


settings = Settings()