"""SQLAlchemy persistence models for junction snapshots and event history."""

from datetime import datetime

from sqlalchemy import JSON, DateTime, DDL, String, event
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db import Base


class JunctionSnapshot(Base):
    __tablename__ = "junctions"

    junction_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    desired_signals: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    actual_signals: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    queues: Mapped[dict[str, int]] = mapped_column(JSON, nullable=False)
    queued_vehicles: Mapped[dict[str, dict[str, int]]] = mapped_column(
        JSON, nullable=False
    )
    queue_wait_started_at: Mapped[dict[str, str | None]] = mapped_column(
        JSON, nullable=False
    )
    last_sequence_no_by_vehicle: Mapped[dict[str, int]] = mapped_column(
        JSON, nullable=False
    )
    mode: Mapped[str] = mapped_column(String, nullable=False)
    phase: Mapped[str] = mapped_column(String, nullable=False)
    phase_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_green_directions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    manual_direction: Mapped[str | None] = mapped_column(String, nullable=True)
    manual_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    emergency_direction: Mapped[str | None] = mapped_column(String, nullable=True)


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    junction_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AuditLogEntry(Base):
    __tablename__ = "audit_log"

    entry_id: Mapped[str] = mapped_column(String, primary_key=True)
    junction_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String, nullable=False, index=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    details: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)


event.listen(
    AuditLogEntry.__table__,
    "after_create",
    DDL(
        "CREATE TRIGGER IF NOT EXISTS audit_log_no_update "
        "BEFORE UPDATE ON audit_log BEGIN "
        "SELECT RAISE(ABORT, 'audit_log is append-only'); END"
    ).execute_if(dialect="sqlite"),
)
event.listen(
    AuditLogEntry.__table__,
    "after_create",
    DDL(
        "CREATE TRIGGER IF NOT EXISTS audit_log_no_delete "
        "BEFORE DELETE ON audit_log BEGIN "
        "SELECT RAISE(ABORT, 'audit_log is append-only'); END"
    ).execute_if(dialect="sqlite"),
)
