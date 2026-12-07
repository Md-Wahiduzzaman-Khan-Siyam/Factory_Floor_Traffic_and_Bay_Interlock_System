"""Validated, deduplicated telemetry ingestion."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.application.junction_manager import JunctionManager
from app.domain.models import AuditEntry, Event, Junction
from app.infrastructure.repositories import AuditRepository, ProcessedEventRepository


@dataclass(frozen=True)
class TelemetryResult:
    event_id: str
    junction_id: str
    accepted: bool
    duplicate: bool
    out_of_order: bool
    queue_size: int


class TelemetryIngestionService:
    def __init__(self, manager: JunctionManager) -> None:
        self._manager = manager

    async def ingest(self, event: Event) -> TelemetryResult:
        if event.sequence_no < 0:
            raise ValueError("sequence_no must be non-negative")

        def process(junction: Junction, session: Session) -> TelemetryResult:
            now = self._manager.now()
            processed = ProcessedEventRepository(session)
            if not processed.mark_processed(event.event_id, event.junction_id, now):
                return TelemetryResult(
                    event_id=event.event_id,
                    junction_id=event.junction_id,
                    accepted=False,
                    duplicate=True,
                    out_of_order=False,
                    queue_size=junction.queues[event.direction],
                )

            last_sequence = junction.last_sequence_no_by_vehicle.get(event.vehicle_id)
            if last_sequence is not None and event.sequence_no <= last_sequence:
                AuditRepository(session).append(
                    AuditEntry(
                        entry_id=f"sequence:{event.event_id}",
                        junction_id=event.junction_id,
                        action="OUT_OF_ORDER_EVENT_IGNORED",
                        occurred_at=now,
                        details={
                            "event_id": event.event_id,
                            "vehicle_id": event.vehicle_id,
                            "direction": event.direction.value,
                            "sequence_no": str(event.sequence_no),
                            "last_sequence_no": str(last_sequence),
                        },
                    )
                )
                return TelemetryResult(
                    event_id=event.event_id,
                    junction_id=event.junction_id,
                    accepted=False,
                    duplicate=False,
                    out_of_order=True,
                    queue_size=junction.queues[event.direction],
                )

            junction.last_sequence_no_by_vehicle[event.vehicle_id] = (
                event.sequence_no
            )
            audit_entries = self._manager.engine.handle_event(
                junction, event, now
            )
            AuditRepository(session).append_many(audit_entries)
            return TelemetryResult(
                event_id=event.event_id,
                junction_id=event.junction_id,
                accepted=True,
                duplicate=False,
                out_of_order=False,
                queue_size=junction.queues[event.direction],
            )

        return await self._manager.run(event.junction_id, process)
