from shared.config.base import Settings


class UsersSettings(Settings):
    app_name: str = "Users Service"
    debug: bool = True
    database_url: str = "sqlite:///./users.db"
    secret_key: str = "users-secret-key-change-in-production"


settings = UsersSettings()
