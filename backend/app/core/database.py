from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.core.logging import logger
from app.models.db_models import Base

# SQLite by default; PostgreSQL through the synchronous psycopg2 driver.
db_url = settings.DATABASE_URL
if db_url.startswith("postgres://"):
    # SQLAlchemy 2.0 requires postgresql://
    db_url = db_url.replace("postgres://", "postgresql://", 1)
if db_url.startswith("postgresql+asyncpg://"):
    # The engine is synchronous, so an asyncpg URL cannot work; use psycopg2 instead.
    db_url = db_url.replace("postgresql+asyncpg://", "postgresql://", 1)

if db_url.startswith("sqlite"):
    # SQLite: let SQLAlchemy pick the pool (file and in-memory URLs need different ones)
    engine_kwargs = {"connect_args": {"check_same_thread": False}}
else:
    engine_kwargs = {"pool_pre_ping": True, "pool_size": 10, "max_overflow": 20}

engine = create_engine(db_url, echo=False, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """Initializes the database schema for either PostgreSQL or SQLite."""
    dialect_name = engine.dialect.name
    logger.info(f"Initializing {dialect_name.upper()} relational database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info(f"{dialect_name.upper()} database initialized successfully.")

def get_session():
    """Dependency for obtaining database sessions with automatic cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
