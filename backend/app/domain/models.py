"""Pure-Python domain types for junction control."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Direction(str, Enum):
    NORTH = "NORTH"
    SOUTH = "SOUTH"
    EAST = "EAST"
    WEST = "WEST"


class SignalState(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    ALL_RED = "ALL_RED"


class Phase(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    ALL_RED = "ALL_RED"


class Mode(str, Enum):
    AUTOMATIC = "AUTOMATIC"
    MANUAL = "MANUAL"
    EMERGENCY = "EMERGENCY"
    DEGRADED = "DEGRADED"
    FAIL_SAFE = "FAIL_SAFE"


class VehicleType(int, Enum):
    EMPLOYEE_VEHICLE = 1
    FORKLIFT = 2
    TRUCK = 3
    EMERGENCY = 4


class EventType(str, Enum):
    VEHICLE_ARRIVED = "VEHICLE_ARRIVED"
    VEHICLE_CLEARED = "VEHICLE_CLEARED"


class CommandType(str, Enum):
    MANUAL_GREEN_REQUEST = "MANUAL_GREEN_REQUEST"
    RETURN_TO_AUTOMATIC = "RETURN_TO_AUTOMATIC"


class ControllerAckStatus(str, Enum):
    ACK = "ACK"
    NACK = "NACK"
    OFFLINE = "OFFLINE"
    TIMEOUT = "TIMEOUT"


@dataclass
class Junction:
    junction_id: str
    name: str
    desired_signals: dict[Direction, SignalState] = field(
        default_factory=lambda: {
            direction: SignalState.RED for direction in Direction
        }
    )
    actual_signals: dict[Direction, SignalState] = field(
        default_factory=lambda: {
            direction: SignalState.RED for direction in Direction
        }
    )
    queues: dict[Direction, int] = field(
        default_factory=lambda: {direction: 0 for direction in Direction}
    )
    queued_vehicles: dict[Direction, dict[str, VehicleType]] = field(
        default_factory=lambda: {direction: {} for direction in Direction}
    )
    queue_wait_started_at: dict[Direction, datetime | None] = field(
        default_factory=lambda: {direction: None for direction in Direction}
    )
    last_sequence_no_by_vehicle: dict[str, int] = field(default_factory=dict)
    mode: Mode = Mode.AUTOMATIC
    phase: Phase = Phase.ALL_RED
    phase_started_at: datetime | None = None
    next_green_directions: tuple[Direction, ...] = ()
    manual_direction: Direction | None = None
    manual_expires_at: datetime | None = None
    emergency_direction: Direction | None = None


@dataclass(frozen=True)
class Event:
    event_id: str
    junction_id: str
    vehicle_id: str
    vehicle_type: VehicleType
    direction: Direction
    event_type: EventType
    sequence_no: int
    timestamp: datetime


@dataclass(frozen=True)
class Command:
    command_id: str
    junction_id: str
    command_type: CommandType
    requested_at: datetime
    direction: Direction | None = None


@dataclass(frozen=True)
class ControllerAck:
    junction_id: str
    status: ControllerAckStatus
    acknowledged_signals: dict[Direction, SignalState] | None = None


@dataclass(frozen=True)
class AuditEntry:
    entry_id: str
    junction_id: str
    action: str
    occurred_at: datetime
    details: dict[str, str] = field(default_factory=dict)
