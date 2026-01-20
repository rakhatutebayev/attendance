"""
Database configuration and session management
"""
from sqlalchemy import create_engine, MetaData
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
import pytz

from app.core.config import settings

# Create engine with timezone support.
# Note: SQLite needs different connect_args and should not use pool sizing options.
_is_sqlite = settings.DATABASE_URL.startswith("sqlite")
_connect_args = {}
_engine_kwargs = {
    "pool_pre_ping": True,
    "echo": settings.DEBUG,
}

if "postgresql" in settings.DATABASE_URL:
    _connect_args = {"options": f"-c timezone={settings.TIMEZONE}"}
elif _is_sqlite:
    _connect_args = {"check_same_thread": False}
else:
    _connect_args = {}

if not _is_sqlite:
    _engine_kwargs.update(
        {
            "pool_size": settings.DB_POOL_SIZE,
            "max_overflow": settings.DB_MAX_OVERFLOW,
        }
    )

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=_connect_args,
    **_engine_kwargs,
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# Metadata for Alembic
metadata = MetaData()


def get_db():
    """Dependency for FastAPI to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_dubai_timezone():
    """Get Dubai timezone object"""
    return pytz.timezone(settings.TIMEZONE)
