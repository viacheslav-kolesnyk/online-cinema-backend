from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import EmailStr


class Settings(BaseSettings):
    PROJECT_NAME: str = "Online Cinema API"
    ENVIRONMENT: str = "development"

    # Relational Database
    DATABASE_URL: str = "postgresql+asyncpg://cinema_user:secure_password_123@localhost:5432/cinema_db"

    # Key-Value Broker Storage
    REDIS_URL: str = "redis://localhost:6379/0"

    # JWT Security Configurations
    JWT_SECRET: str = "super_secure_and_completely_unpredictable_production_secret_key_2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Mail Config (For testing/development logs out to console by default)
    MAIL_FROM: EmailStr = "noreply@onlinecinema.internal"

    # Unified Pydantic v2 Environment Variable Mapping Configuration
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)


settings = Settings()
