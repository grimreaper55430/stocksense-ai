from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from models import Base

# DB: Persistent SQLite storage
DATABASE_URL = "sqlite:///./stocksense.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    # DB: Persistent SQLite storage
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _run_migrations():
    """Safely add new columns to existing tables using ALTER TABLE."""
    with engine.connect() as conn:
        result = conn.execute(text("PRAGMA table_info(trades)"))
        existing = {row[1] for row in result.fetchall()}
        if "r_multiple" not in existing:
            conn.execute(text("ALTER TABLE trades ADD COLUMN r_multiple FLOAT"))
        if "setup_type" not in existing:
            conn.execute(text("ALTER TABLE trades ADD COLUMN setup_type VARCHAR(50) DEFAULT ''"))
        conn.commit()


def create_tables():
    # DB: Persistent SQLite storage — creates all tables on first run
    Base.metadata.create_all(bind=engine)
    _run_migrations()
