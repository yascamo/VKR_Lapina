from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MON_", env_file=".env", case_sensitive=False)

    database_url: str = "postgresql+asyncpg://postgres:1111@localhost:5432/monitoring"

    # JWT settings
    jwt_secret: str = "change-this-in-prod"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24

    # CORS
    cors_allow_origins: list[str] = ["*"]

    # Rate limit
    rate_per_min_login: int = 20
    rate_per_min_stats: int = 120
    # Optional URL of local Telegram bot service that accepts POST {"chat_id":..., "text":...}
    telegram_bot_url: str | None = "http://localhost:5000/send?secret=optional-shared-secret-for-incoming-posts"
    # Optional shared secret for bot -> server relay endpoint
    telegram_bot_secret: str | None = "optional-shared-secret-for-incoming-posts"


settings = Settings()


