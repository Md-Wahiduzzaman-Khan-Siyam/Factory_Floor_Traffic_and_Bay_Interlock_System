"""Framework-independent junction behavior and command arbitration."""

from datetime import datetime, timedelta

from app.domain.models import (
    AuditEntry,
    Command,
    CommandType,
    ControllerAck,
    ControllerAckStatus,
    Direction,
    Event,
    EventType,
    Junction,
    Mode,
    Phase,
    SignalState,
    VehicleType,
)
from app.domain.scheduler import choose_next_axis
from app.domain.state_machine import advance_phase, start_transition

MANUAL_OVERRIDE_SECONDS = 60


class CommandRejected(ValueError):
    """Raised when an operator command conflicts with the active control mode."""


class JunctionEngine:
    """Mutate junction state deterministically using only the supplied time."""

    def handle_event(
        self, junction: Junction, event: Event, now: datetime
    ) -> list[AuditEntry]:
        if event.junction_id != junction.junction_id:
            raise ValueError("Event junction_id does not match the junction")

        queued = junction.queued_vehicles[event.direction]
        if event.event_type is EventType.VEHICLE_ARRIVED:
            junction.queues[event.direction] = max(
                0, junction.queues[event.direction]
            )
            if event.vehicle_id not in queued:
                was_empty = junction.queues[event.direction] == 0
                queued[event.vehicle_id] = event.vehicle_type
                junction.queues[event.direction] += 1
                if was_empty:
                    junction.queue_wait_started_at[event.direction] = now
            if (
                event.vehicle_type is VehicleType.EMERGENCY
                and junction.mode is not Mode.FAIL_SAFE
            ):
                self._activate_emergency(junction, event.direction, now)
        else:
            was_queued = queued.pop(event.vehicle_id, None) is not None
            junction.queues[event.direction] = max(
                0, junction.queues[event.direction]
            )
            if was_queued or not queued:
                junction.queues[event.direction] = max(
                    0, junction.queues[event.direction] - 1
                )
            if junction.queues[event.direction] == 0:
                queued.clear()
                junction.queue_wait_started_at[event.direction] = None

            if (
                event.vehicle_type is VehicleType.EMERGENCY
                and junction.emergency_direction == event.direction
                and not self._has_emergency(junction, event.direction)
            ):
                next_emergency = self._next_emergency_direction(junction)
                if next_emergency is None:
                    junction.mode = Mode.AUTOMATIC
                    junction.emergency_direction = None
                    self._schedule_automatic(junction, now)
                else:
                    self._activate_emergency(junction, next_emergency, now)

        return [
            self._audit(
                junction,
                f"TELEMETRY_{event.event_type.value}",
                now,
                f"event:{event.event_id}",
                {
                    "event_id": event.event_id,
                    "direction": event.direction.value,
                    "queue_size": str(junction.queues[event.direction]),
                },
            )
        ]

    def handle_command(
        self, junction: Junction, command: Command, now: datetime
    ) -> list[AuditEntry]:
        if command.junction_id != junction.junction_id:
            raise ValueError("Command junction_id does not match the junction")
        if junction.mode is Mode.FAIL_SAFE:
            raise CommandRejected("Fail-safe junction requires explicit recovery")

        if command.command_type is CommandType.MANUAL_GREEN_REQUEST:
            self._manual_green_request(junction, command.direction, now)
        elif command.command_type is CommandType.RETURN_TO_AUTOMATIC:
            if junction.mode is Mode.EMERGENCY:
                raise CommandRejected("Emergency control cannot be cancelled manually")
            junction.mode = Mode.AUTOMATIC
            junction.manual_direction = None
            junction.manual_expires_at = None
            self._schedule_automatic(junction, now)

        return [
            self._audit(
                junction,
                command.command_type.value,
                now,
                f"command:{command.command_id}",
                {
                    "command_id": command.command_id,
                    "mode": junction.mode.value,
                },
            )
        ]

    def handle_ack(
        self, junction: Junction, ack: ControllerAck, now: datetime
    ) -> list[AuditEntry]:
        if ack.junction_id != junction.junction_id:
            raise ValueError("Acknowledgment junction_id does not match the junction")

        if ack.status is ControllerAckStatus.ACK:
            junction.actual_signals = dict(
                ack.acknowledged_signals or junction.desired_signals
            )
            if junction.actual_signals != junction.desired_signals:
                junction.mode = Mode.DEGRADED
            elif junction.mode is Mode.DEGRADED:
                junction.mode = Mode.AUTOMATIC
        elif junction.mode is not Mode.FAIL_SAFE:
            if ack.status is ControllerAckStatus.NACK:
                junction.mode = Mode.DEGRADED
            else:
                junction.mode = Mode.FAIL_SAFE
                junction.desired_signals = {
                    direction: SignalState.ALL_RED for direction in Direction
                }
                junction.phase = Phase.ALL_RED
                junction.phase_started_at = now
                junction.next_green_directions = ()
                junction.manual_direction = None
                junction.manual_expires_at = None
                junction.emergency_direction = None

        return [
            self._audit(
                junction,
                f"CONTROLLER_{ack.status.value}",
                now,
                f"controller:{junction.junction_id}:{now.isoformat()}",
                {
                    "status": ack.status.value,
                    "signals_match": str(
                        junction.actual_signals == junction.desired_signals
                    ).lower(),
                    "mode": junction.mode.value,
                    "desired_signals": ",".join(
                        f"{direction.value}:{signal.value}"
                        for direction, signal in junction.desired_signals.items()
                    ),
                    "actual_signals": ",".join(
                        f"{direction.value}:{signal.value}"
                        for direction, signal in junction.actual_signals.items()
                    ),
                },
            )
        ]

    def tick(self, junction: Junction, now: datetime) -> list[AuditEntry]:
        actions: list[str] = []
        if (
            junction.mode is Mode.MANUAL
            and junction.manual_expires_at is not None
            and now >= junction.manual_expires_at
        ):
            junction.mode = Mode.AUTOMATIC
            junction.manual_direction = None
            junction.manual_expires_at = None
            actions.append("MANUAL_OVERRIDE_EXPIRED")

        previous_phase = junction.phase
        previous_signals = junction.desired_signals.copy()
        if junction.mode is Mode.AUTOMATIC:
            self._schedule_automatic(junction, now)
        advance_phase(junction, now)
        if junction.mode is Mode.AUTOMATIC:
            self._schedule_automatic(junction, now)

        if (
            junction.phase is not previous_phase
            or junction.desired_signals != previous_signals
        ):
            actions.append("SIGNAL_PHASE_ADVANCED")

        return [
            self._audit(
                junction,
                action,
                now,
                f"tick:{action}:{now.isoformat()}",
                {"phase": junction.phase.value, "mode": junction.mode.value},
            )
            for action in actions
        ]

    def _manual_green_request(
        self, junction: Junction, direction: Direction | None, now: datetime
    ) -> None:
        if direction is None:
            raise CommandRejected("MANUAL_GREEN_REQUEST requires a direction")
        if junction.mode is Mode.EMERGENCY:
            raise CommandRejected("Emergency control takes priority over manual mode")
        if (
            junction.mode is Mode.MANUAL
            and junction.manual_direction is not direction
        ):
            raise CommandRejected(
                "A conflicting manual request requires RETURN_TO_AUTOMATIC first"
            )

        self._request_green(junction, direction, now)
        junction.mode = Mode.MANUAL
        junction.manual_direction = direction
        junction.manual_expires_at = now + timedelta(
            seconds=MANUAL_OVERRIDE_SECONDS
        )

    def _request_green(
        self, junction: Junction, direction: Direction, now: datetime
    ) -> None:
        if junction.phase is Phase.GREEN:
            current_green = {
                current_direction
                for current_direction, state in junction.desired_signals.items()
                if state is SignalState.GREEN
            }
            if current_green != {direction}:
                start_transition(junction, (direction,), now)
            return

        junction.next_green_directions = (direction,)
        if junction.phase_started_at is None:
            junction.phase_started_at = now

    def _activate_emergency(
        self, junction: Junction, direction: Direction, now: datetime
    ) -> None:
        junction.mode = Mode.EMERGENCY
        junction.manual_direction = None
        junction.manual_expires_at = None
        junction.emergency_direction = direction

        if junction.phase is Phase.GREEN:
            start_transition(
                junction,
                (direction,),
                now,
                force_clearance=True,
            )
        else:
            junction.next_green_directions = (direction,)
            if junction.phase_started_at is None:
                junction.phase_started_at = now

    def _schedule_automatic(self, junction: Junction, now: datetime) -> None:
        next_axis = choose_next_axis(junction, now)
        if junction.phase is Phase.GREEN:
            current_green = {
                direction
                for direction, state in junction.desired_signals.items()
                if state is SignalState.GREEN
            }
            if current_green != set(next_axis):
                start_transition(junction, next_axis, now)
        else:
            junction.next_green_directions = next_axis
            if junction.phase_started_at is None:
                junction.phase_started_at = now

    @staticmethod
    def _has_emergency(junction: Junction, direction: Direction) -> bool:
        return any(
            vehicle_type is VehicleType.EMERGENCY
            for vehicle_type in junction.queued_vehicles[direction].values()
        )

    @staticmethod
    def _next_emergency_direction(junction: Junction) -> Direction | None:
        return next(
            (
                direction
                for direction in Direction
                if JunctionEngine._has_emergency(junction, direction)
            ),
            None,
        )

    @staticmethod
    def _audit(
        junction: Junction,
        action: str,
        now: datetime,
        entry_id: str,
        details: dict[str, str],
    ) -> AuditEntry:
        return AuditEntry(
            entry_id=entry_id,
            junction_id=junction.junction_id,
            action=action,
            occurred_at=now,
            details=details,
        )
