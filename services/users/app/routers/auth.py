from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from services.users.app.database import get_db
from services.users.app.schemas import TokenRefresh, TokenResponse, UserCreate, UserLogin, UserResponse
from services.users.app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    return UserService(db).register(data)


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, db: Session = Depends(get_db)):
    return UserService(db).login(data.email, data.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(data: TokenRefresh, db: Session = Depends(get_db)):
    from services.users.app.auth.jwt import verify_token, create_tokens
    payload = verify_token(data.refresh_token)
    if payload.get("type") != "refresh":
        from shared.exceptions.base import UnauthorizedError
        raise UnauthorizedError("Invalid token type")

    user_id = payload.get("sub")
    service = UserService(db)
    user = service.get_by_id(user_id)
    return create_tokens(user.id, user.email)
