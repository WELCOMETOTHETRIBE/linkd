"""Database session management"""
from contextlib import contextmanager
from sqlmodel import create_engine, SQLModel, Session
from app.config import settings

# Create engine
engine = create_engine(settings.DB_URL, echo=False)


@contextmanager
def get_session():
    """Context manager for database sessions"""
    with Session(engine) as session:
        yield session


def init_db():
    """Initialize database tables"""
    SQLModel.metadata.create_all(engine)

