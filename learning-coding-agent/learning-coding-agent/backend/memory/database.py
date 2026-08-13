"""
Database engine + session management.

Uses SQLite by default, stored under `data/agent.db`, so the developer
profile survives application restarts.
"""

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.memory.models import Base

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.environ.get("AGENT_DB_PATH", os.path.join(DATA_DIR, "agent.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Create all tables if they don't already exist. Safe to call repeatedly."""
    Base.metadata.create_all(bind=engine)


@contextmanager
def get_session():
    """Context-managed session, so callers never forget to close/commit."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_db():
    """Drop and recreate all tables -- used by POST /profile/reset."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
