from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.domain.engine import CommandRejected, JunctionEngine
from app.domain.models import (
    AuditEntry,
    Command,
    CommandType,
    Direction,
    Junction,
    Mode,
    Phase,
    SignalState,
    VehicleType,
)
from app.infrastructure.db import Base
from app.infrastructure.orm_models import AuditLogEntry
from app.infrastructure.repositories import (
    AuditRepository,
    JunctionRepository,
    ProcessedEventRepository,
    recover_interrupted_transitions,
)


@pytest.fixture
def session():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    with Session(test_engine) as test_session:
        yield test_session
    test_engine.dispose()


def test_junction_snapshot_round_trips_domain_state(session: Session) -> None:
    junction = Junction(junction_id="j-1", name="Junction 1")
    started_at = datetime(2026, 1, 1, 12, 0)
    junction.desired_signals[Direction.NORTH] = SignalState.YELLOW
    junction.actual_signals[Direction.NORTH] = SignalState.GREEN
    junction.queues[Direction.NORTH] = 1
    junction.queued_vehicles[Direction.NORTH]["truck-1"] = VehicleType.TRUCK
    junction.queue_wait_started_at[Direction.NORTH] = started_at
    junction.last_sequence_no_by_vehicle["truck-1"] = 4
    junction.mode = Mode.MANUAL
    junction.phase = Phase.YELLOW
    junction.phase_started_at = started_at
    junction.next_green_directions = (Direction.EAST, Direction.WEST)
    junction.manual_direction = Direction.NORTH
    junction.manual_expires_at = started_at + timedelta(seconds=60)

    repository = JunctionRepository(session)
    repository.save(junction)
    session.commit()

    loaded = repository.get("j-1")

    assert loaded is not None
    assert loaded.desired_signals[Direction.NORTH] is SignalState.YELLOW
    assert loaded.actual_signals[Direction.NORTH] is SignalState.GREEN
    assert loaded.queues[Direction.NORTH] == 1
    assert loaded.queued_vehicles[Direction.NORTH]["truck-1"] is VehicleType.TRUCK
    assert loaded.queue_wait_started_at[Direction.NORTH] == started_at
    assert loaded.last_sequence_no_by_vehicle == {"truck-1": 4}
    assert loaded.mode is Mode.MANUAL
    assert loaded.phase is Phase.YELLOW
    assert loaded.next_green_directions == (Direction.EAST, Direction.WEST)
    assert loaded.manual_direction is Direction.NORTH
    assert loaded.manual_expires_at == started_at + timedelta(seconds=60)


def test_processed_event_ids_are_deduplicated(session: Session) -> None:
    repository = ProcessedEventRepository(session)
    now = datetime(2026, 1, 1, 12, 0)

    assert repository.mark_processed("event-1", "j-1", now)
    session.commit()

    assert not repository.mark_processed("event-1", "j-1", now)
    assert repository.contains("event-1")


def test_audit_entries_are_append_only(session: Session) -> None:
    repository = AuditRepository(session)
    entry = AuditEntry(
        entry_id="audit-1",
        junction_id="j-1",
        action="TEST",
        occurred_at=datetime(2026, 1, 1, 12, 0),
        details={"key": "value"},
    )
    repository.append(entry)
    session.commit()

    with pytest.raises(IntegrityError, match="append-only"):
        session.execute(
            update(AuditLogEntry)
            .where(AuditLogEntry.entry_id == "audit-1")
            .values(action="CHANGED")
        )
    session.rollback()

    assert repository.list_for_junction("j-1") == [entry]


def test_startup_recovery_sets_interrupted_junction_fail_safe(
    session: Session,
) -> None:
    interrupted = Junction(junction_id="j-1", name="Junction 1")
    interrupted.desired_signals[Direction.NORTH] = SignalState.YELLOW
    interrupted.actual_signals[Direction.NORTH] = SignalState.GREEN
    interrupted.phase = Phase.YELLOW
    interrupted.phase_started_at = datetime(2026, 1, 1, 12, 0)
    interrupted.next_green_directions = (Direction.EAST, Direction.WEST)
    interrupted.mode = Mode.EMERGENCY
    stable = Junction(junction_id="j-2", name="Junction 2")
    stable.phase = Phase.GREEN
    stable.desired_signals[Direction.NORTH] = SignalState.GREEN
    all_red = Junction(junction_id="j-3", name="Junction 3")
    all_red.phase = Phase.ALL_RED
    all_red.phase_started_at = datetime(2026, 1, 1, 12, 0)
    all_red.next_green_directions = (Direction.EAST, Direction.WEST)
    JunctionRepository(session).save(interrupted)
    JunctionRepository(session).save(stable)
    JunctionRepository(session).save(all_red)
    session.commit()

    now = datetime(2026, 1, 1, 12, 1)
    recovered = recover_interrupted_transitions(session, now)

    assert recovered == ["j-1", "j-3"]
    loaded = JunctionRepository(session).get("j-1")
    assert loaded is not None
    assert loaded.mode is Mode.FAIL_SAFE
    assert loaded.phase is Phase.ALL_RED
    assert set(loaded.desired_signals.values()) == {SignalState.ALL_RED}
    assert loaded.actual_signals[Direction.NORTH] is SignalState.GREEN
    assert loaded.next_green_directions == ()
    assert AuditRepository(session).list_for_junction("j-1")[0].action == (
        "STARTUP_FAIL_SAFE_RECOVERY"
    )
    with pytest.raises(CommandRejected, match="Fail-safe"):
        JunctionEngine().handle_command(
            loaded,
            Command(
                command_id="cmd-1",
                junction_id="j-1",
                command_type=CommandType.RETURN_TO_AUTOMATIC,
                requested_at=now,
            ),
            now,
        )

    assert JunctionRepository(session).get("j-2").phase is Phase.GREEN
