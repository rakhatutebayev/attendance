"""
Application configuration
"""
from pydantic_settings import BaseSettings
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings"""
    
    # Application
    APP_NAME: str = "HR Attendance & Timesheet System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    
    # Security
    SECRET_KEY: str = os.getenv("SECRET_KEY", "change-me-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    # Database
    # Default to a local SQLite DB for dev runs on macOS/Windows.
    # Production should override via env DATABASE_URL to PostgreSQL.
    _default_sqlite_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "hr_attendance.db")
    )
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{_default_sqlite_path}")
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    
    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Celery
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
    
    # File Storage (MANDATORY - Local filesystem)
    _default_storage_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "..", "_storage")
    )
    STORAGE_PATH: str = os.getenv("STORAGE_PATH", _default_storage_path)
    STORAGE_EMPLOYEES_PHOTOS: str = "employees/photos"
    STORAGE_LEAVES_ATTACHMENTS: str = "leaves/attachments"
    STORAGE_EXPORTS: str = "exports"
    
    # Timezone
    TIMEZONE: str = "Asia/Dubai"
    
    # Pagination
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 1000
    
    # Device Integration
    DEVICE_SYNC_INTERVAL_SECONDS: int = 300  # 5 minutes
    DEVICE_PULL_TIMEOUT: int = 30
    DEVICE_PUSH_ENABLED: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()


def get_storage_paths() -> dict:
    """Get all storage paths"""
    base = settings.STORAGE_PATH
    return {
        "base": base,
        "employees_photos": os.path.join(base, settings.STORAGE_EMPLOYEES_PHOTOS),
        "leaves_attachments": os.path.join(base, settings.STORAGE_LEAVES_ATTACHMENTS),
        "exports": os.path.join(base, settings.STORAGE_EXPORTS),
    }


def ensure_storage_paths():
    """Ensure all storage directories exist with correct permissions"""
    from app.utils.storage import storage_manager
    return storage_manager.ensure_storage_paths()
