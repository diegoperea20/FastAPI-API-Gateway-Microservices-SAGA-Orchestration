from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from services.users.app.auth.dependencies import get_current_superuser, get_current_user
from services.users.app.database import get_db
from services.users.app.models import User
from services.users.app.schemas import UserResponse, UserUpdate
from services.users.app.services.user_service import UserService
from shared.schemas.base import MessageResponse

router = APIRouter(tags=["Users"])


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse)
def update_me(data: UserUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return UserService(db).update(current_user.id, data)


@router.get("/", response_model=List[UserResponse])
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_superuser),
):
    return UserService(db).get_all(skip, limit)


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_superuser)):
    return UserService(db).get_by_id(user_id)


@router.put("/{user_id}", response_model=UserResponse)
def update_user(user_id: str, data: UserUpdate, db: Session = Depends(get_db), _: User = Depends(get_current_superuser)):
    return UserService(db).update(user_id, data)


@router.delete("/{user_id}", response_model=MessageResponse)
def deactivate_user(user_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_superuser)):
    UserService(db).deactivate(user_id)
    return MessageResponse(message="User deactivated successfully")
