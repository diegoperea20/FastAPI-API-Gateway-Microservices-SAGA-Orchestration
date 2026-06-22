from fastapi import Depends, Header
from sqlalchemy.orm import Session

from services.users.app.auth.jwt import verify_token
from services.users.app.database import get_db
from services.users.app.models import User
from shared.exceptions.base import UnauthorizedError


def get_current_user(
    authorization: str = Header(..., description="Bearer <token>"),
    db: Session = Depends(get_db),
) -> User:
    if not authorization.startswith("Bearer "):
        raise UnauthorizedError("Invalid authorization header format")

    token = authorization.split(" ")[1]
    try:
        payload = verify_token(token)
    except Exception:
        raise UnauthorizedError("Invalid or expired token")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Token missing subject claim")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise UnauthorizedError("User not found")
    if not user.is_active:
        raise UnauthorizedError("Inactive user")

    return user


def get_current_superuser(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_superuser:
        from shared.exceptions.base import ForbiddenError
        raise ForbiddenError("Admin access required")
    return current_user
