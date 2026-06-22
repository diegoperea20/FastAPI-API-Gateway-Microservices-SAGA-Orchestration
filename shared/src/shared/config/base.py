from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Microservice"
    debug: bool = False
    database_url: str = "sqlite:///./data.db"
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 15
    refresh_token_expire_minutes: int = 10080
    algorithm: str = "HS256"
    allowed_hosts: list[str] = ["*"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
