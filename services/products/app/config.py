from shared.config.base import Settings


class ProductsSettings(Settings):
    app_name: str = "Products Service"
    debug: bool = True
    database_url: str = "sqlite:///./products.db"
    secret_key: str = "products-secret-key-change-in-production"


settings = ProductsSettings()
