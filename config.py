from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int
    ALGORITHM: str
    APP_BASE_URL: str = "http://127.0.0.1:8000"

    model_config = SettingsConfigDict(env_file='.env', extra='ignore')


settings = Settings()