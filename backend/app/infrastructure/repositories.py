"""Persistence repositories and startup recovery for junction state."""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.domain.models import (
    AuditEntry,
    Direction,
    Junction,
    Mode,
    Phase,
    SignalState,
    VehicleType,
)
from app.infrastructure.orm_models import AuditLogEntry, JunctionSnapshot, ProcessedEvent


class JunctionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, junction_id: str) -> Junction | None:
        snapshot = self._session.get(JunctionSnapshot, junction_id)
        return _junction_from_snapshot(snapshot) if snapshot is not None else None

    def list_all(self) -> list[Junction]:
        snapshots = self._session.scalars(
            select(JunctionSnapshot).order_by(JunctionSnapshot.junction_id)
        )
        return [_junction_from_snapshot(snapshot) for snapshot in snapshots]

    def save(self, junction: Junction) -> None:
        snapshot = self._session.get(JunctionSnapshot, junction.junction_id)
        if snapshot is None:
            snapshot = JunctionSnapshot(
                junction_id=junction.junction_id,
                name=junction.name,
            )
            self._session.add(snapshot)

        for field_name, value in _junction_to_snapshot(junction).items():
            setattr(snapshot, field_name, value)
        self._session.flush()


class ProcessedEventRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def contains(self, event_id: str) -> bool:
        return self._session.get(ProcessedEvent, event_id) is not None

    def mark_processed(
        self, event_id: str, junction_id: str, processed_at: datetime
    ) -> bool:
        statement = (
            sqlite_insert(ProcessedEvent)
            .values(
                event_id=event_id,
                junction_id=junction_id,
                processed_at=processed_at,
            )
            .on_conflict_do_nothing(index_elements=[ProcessedEvent.event_id])
        )
        result = self._session.execute(statement)
        return result.rowcount == 1


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, entry: AuditEntry) -> None:
        self._session.add(
            AuditLogEntry(
                entry_id=entry.entry_id,
                junction_id=entry.junction_id,
                action=entry.action,
                occurred_at=entry.occurred_at,
                details=dict(entry.details),
            )
        )
        self._session.flush()

    def append_many(self, entries: Iterable[AuditEntry]) -> None:
        self._session.add_all(
            [
                AuditLogEntry(
                    entry_id=entry.entry_id,
                    junction_id=entry.junction_id,
                    action=entry.action,
                    occurred_at=entry.occurred_at,
                    details=dict(entry.details),
                )
                for entry in entries
            ]
        )
        self._session.flush()

    def list_for_junction(
        self,
        junction_id: str,
        action: str | None = None,
        direction: str | None = None,
        mode: str | None = None,
    ) -> list[AuditEntry]:
        statement = select(AuditLogEntry).where(
            AuditLogEntry.junction_id == junction_id
        )
        if action is not None:
            statement = statement.where(AuditLogEntry.action == action)
        if direction is not None:
            statement = statement.where(
                AuditLogEntry.details["direction"].as_string() == direction
            )
        if mode is not None:
            statement = statement.where(
                AuditLogEntry.details["mode"].as_string() == mode
            )
        rows = self._session.scalars(
            statement.order_by(
                AuditLogEntry.occurred_at.desc(), AuditLogEntry.entry_id
            )
        )
        return [
            AuditEntry(
                entry_id=row.entry_id,
                junction_id=row.junction_id,
                action=row.action,
                occurred_at=row.occurred_at,
                details=dict(row.details),
            )
            for row in rows
        ]


def recover_interrupted_transitions(session: Session, now: datetime) -> list[str]:
    """Persist all-red fail-safe state for transitions interrupted by a restart."""
    junction_repository = JunctionRepository(session)
    audit_repository = AuditRepository(session)
    recovered: list[str] = []

    for junction in junction_repository.list_all():
        interrupted = junction.phase is Phase.YELLOW or (
            junction.phase is Phase.ALL_RED
            and bool(junction.next_green_directions)
        )
        if not interrupted:
            continue

        junction.desired_signals = {
            direction: SignalState.ALL_RED for direction in Direction
        }
        junction.phase = Phase.ALL_RED
        junction.phase_started_at = now
        junction.next_green_directions = ()
        junction.mode = Mode.FAIL_SAFE
        junction.manual_direction = None
        junction.manual_expires_at = None
        junction.emergency_direction = None
        junction_repository.save(junction)
        audit_repository.append(
            AuditEntry(
                entry_id=f"startup-recovery:{junction.junction_id}:{now.isoformat()}",
                junction_id=junction.junction_id,
                action="STARTUP_FAIL_SAFE_RECOVERY",
                occurred_at=now,
                details={
                    "phase": Phase.ALL_RED.value,
                    "mode": Mode.FAIL_SAFE.value,
                    "actual_signals_preserved": "true",
                },
            )
        )
        recovered.append(junction.junction_id)

    session.commit()
    return recovered


def _junction_to_snapshot(junction: Junction) -> dict[str, object]:
    return {
        "name": junction.name,
        "desired_signals": {
            direction.value: state.value
            for direction, state in junction.desired_signals.items()
        },
        "actual_signals": {
            direction.value: state.value
            for direction, state in junction.actual_signals.items()
        },
        "queues": {
            direction.value: count for direction, count in junction.queues.items()
        },
        "queued_vehicles": {
            direction.value: {
                vehicle_id: int(vehicle_type)
                for vehicle_id, vehicle_type in vehicles.items()
            }
            for direction, vehicles in junction.queued_vehicles.items()
        },
        "queue_wait_started_at": {
            direction.value: started_at.isoformat() if started_at else None
            for direction, started_at in junction.queue_wait_started_at.items()
        },
        "last_sequence_no_by_vehicle": dict(
            junction.last_sequence_no_by_vehicle
        ),
        "mode": junction.mode.value,
        "phase": junction.phase.value,
        "phase_started_at": junction.phase_started_at,
        "next_green_directions": [
            direction.value for direction in junction.next_green_directions
        ],
        "manual_direction": (
            junction.manual_direction.value if junction.manual_direction else None
        ),
        "manual_expires_at": junction.manual_expires_at,
        "emergency_direction": (
            junction.emergency_direction.value
            if junction.emergency_direction
            else None
        ),
    }


def _junction_from_snapshot(snapshot: JunctionSnapshot) -> Junction:
    return Junction(
        junction_id=snapshot.junction_id,
        name=snapshot.name,
        desired_signals={
            direction: SignalState(
                snapshot.desired_signals.get(direction.value, "RED")
            )
            for direction in Direction
        },
        actual_signals={
            direction: SignalState(
                snapshot.actual_signals.get(direction.value, "RED")
            )
            for direction in Direction
        },
        queues={
            direction: max(0, snapshot.queues.get(direction.value, 0))
            for direction in Direction
        },
        queued_vehicles={
            direction: {
                vehicle_id: VehicleType(vehicle_type)
                for vehicle_id, vehicle_type in snapshot.queued_vehicles.get(
                    direction.value, {}
                ).items()
            }
            for direction in Direction
        },
        queue_wait_started_at={
            direction: (
                datetime.fromisoformat(value)
                if (value := snapshot.queue_wait_started_at.get(direction.value))
                else None
            )
            for direction in Direction
        },
        last_sequence_no_by_vehicle=dict(
            snapshot.last_sequence_no_by_vehicle
        ),
        mode=Mode(snapshot.mode),
        phase=Phase(snapshot.phase),
        phase_started_at=snapshot.phase_started_at,
        next_green_directions=tuple(
            Direction(value) for value in snapshot.next_green_directions
        ),
        manual_direction=(
            Direction(snapshot.manual_direction)
            if snapshot.manual_direction
            else None
        ),
        manual_expires_at=snapshot.manual_expires_at,
        emergency_direction=(
            Direction(snapshot.emergency_direction)
            if snapshot.emergency_direction
            else None
        ),
    )
