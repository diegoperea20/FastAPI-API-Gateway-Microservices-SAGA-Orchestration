from sqlalchemy.orm import Session

from services.users.app.models import User
from services.users.app.schemas import UserCreate, UserUpdate
from shared.exceptions.base import ConflictError, NotFoundError
from shared.security.password import hash_password, verify_password
from services.users.app.auth.jwt import create_tokens


class UserService:
    def __init__(self, db: Session):
        self.db = db

    def register(self, data: UserCreate) -> dict:
        if self.db.query(User).filter(User.email == data.email).first():
            raise ConflictError("Email already registered")
        if self.db.query(User).filter(User.username == data.username).first():
            raise ConflictError("Username already taken")

        user = User(
            email=data.email,
            username=data.username,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)

        tokens = create_tokens(user.id, user.email)
        return {"user": user, **tokens}

    def login(self, email: str, password: str) -> dict:
        user = self.db.query(User).filter(User.email == email).first()
        if not user or not verify_password(password, user.hashed_password):
            raise NotFoundError("Invalid email or password")
        if not user.is_active:
            raise ConflictError("Inactive user")

        tokens = create_tokens(user.id, user.email)
        return {"user": user, **tokens}

    def get_by_id(self, user_id: str) -> User:
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise NotFoundError("User not found")
        return user

    def get_all(self, skip: int = 0, limit: int = 100) -> list[User]:
        return self.db.query(User).offset(skip).limit(limit).all()

    def update(self, user_id: str, data: UserUpdate) -> User:
        user = self.get_by_id(user_id)
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(user, key, value)
        self.db.commit()
        self.db.refresh(user)
        return user

    def deactivate(self, user_id: str) -> None:
        user = self.get_by_id(user_id)
        user.is_active = False
        self.db.commit()
