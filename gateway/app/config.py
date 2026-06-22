from pydantic_settings import BaseSettings


class GatewaySettings(BaseSettings):
    app_name: str = "API Gateway"
    debug: bool = True
    secret_key: str = "users-secret-key-change-in-production"
    users_service_url: str = "http://localhost:8001"
    products_service_url: str = "http://localhost:8002"
    orders_service_url: str = "http://localhost:8003"
    rate_limit_per_minute: int = 60
    allowed_hosts: list[str] = ["*"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = GatewaySettings()

SERVICE_MAP = {
    "users": settings.users_service_url,
    "products": settings.products_service_url,
    "orders": settings.orders_service_url,
}
