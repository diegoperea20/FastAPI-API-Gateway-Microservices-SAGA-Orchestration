from shared.security.jwt import create_access_token, create_refresh_token, decode_token
from services.users.app.config import settings


def create_tokens(user_id: str, email: str) -> dict:
    data = {"sub": user_id, "email": email}
    access_token = create_access_token(data, settings.secret_key, settings.access_token_expire_minutes)
    refresh_token = create_refresh_token(data, settings.secret_key, settings.refresh_token_expire_minutes)
    return {"access_token": access_token, "refresh_token": refresh_token}


def verify_token(token: str) -> dict:
    return decode_token(token, settings.secret_key)
