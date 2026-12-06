"""SQLAlchemy engine/session for SQLite. Keep write transactions short (avoid database-is-locked)."""
DATABASE_URL = "sqlite:///./interlock.db"
