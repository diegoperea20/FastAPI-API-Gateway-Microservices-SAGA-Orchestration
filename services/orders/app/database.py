from shared.database.base import Base, create_session_factory
from services.orders.app.config import settings

SessionLocal, engine = create_session_factory(settings.database_url)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
