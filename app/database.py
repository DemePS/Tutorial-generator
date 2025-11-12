"""Database connection and session management."""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.config import get_settings

settings = get_settings()

# Create engine with optimized settings for free tier
# Use psycopg3 if available (better Python 3.13 support)
database_url = settings.database_url
if "postgresql://" in database_url and "psycopg" not in database_url:
    # SQLAlchemy 2.0+ will automatically use psycopg if installed
    # But we can be explicit
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://")

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_size=2,  # Reduced for free tier
    max_overflow=3,  # Reduced for free tier
    pool_recycle=3600,  # Recycle connections after 1 hour
    echo=settings.debug,
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


