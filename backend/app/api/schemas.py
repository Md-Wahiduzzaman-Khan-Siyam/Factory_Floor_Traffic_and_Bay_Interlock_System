"""Transport-only request and response models."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import (
    CommandType,
    Direction,
    EventType,
    Mode,
    Phase,
    SignalState,
)


class VehicleTypePayload(str, Enum):
    EMPLOYEE_VEHICLE = "EMPLOYEE_VEHICLE"
    FORKLIFT = "FORKLIFT"
    TRUCK = "TRUCK"
    EMERGENCY = "EMERGENCY"


class AckSimulationStatus(str, Enum):
    ACK = "ACK"
    NACK = "NACK"
    OFFLINE = "OFFLINE"
    DELAYED_ACK = "DELAYED_ACK"


class AckResponseStatus(str, Enum):
    ACK = "ACK"
    NACK = "NACK"
    OFFLINE = "OFFLINE"
    DELAYED_ACK = "DELAYED_ACK"
    TIMEOUT = "TIMEOUT"


class TelemetryEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=128)
    junction_id: str = Field(min_length=1, max_length=128)
    vehicle_id: str = Field(min_length=1, max_length=128)
    vehicle_type: VehicleTypePayload
    direction: Direction
    event_type: EventType
    sequence_no: int = Field(ge=0)
    timestamp: datetime


class TelemetryEventResponse(BaseModel):
    junction_id: str
    event_id: str
    accepted: bool
    duplicate: bool
    out_of_order: bool
    queue_size: int


class CreateJunctionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    junction_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)


class CommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command_type: CommandType
    direction: Direction | None = None
    command_id: str | None = Field(default=None, min_length=1, max_length=128)


class ControllerAckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    junction_id: str = Field(min_length=1, max_length=128)
    status: AckSimulationStatus
    delay_ms: int = Field(default=1000, ge=0, le=30_000)


class JunctionResponse(BaseModel):
    junction_id: str
    name: str
    desired_signals: dict[Direction, SignalState]
    actual_signals: dict[Direction, SignalState]
    queues: dict[Direction, int]
    mode: Mode
    phase: Phase
    phase_started_at: datetime | None
    next_green_directions: tuple[Direction, ...]


class AuditEntryResponse(BaseModel):
    entry_id: str
    junction_id: str
    action: str
    occurred_at: datetime
    details: dict[str, str]


class CommandResponse(BaseModel):
    junction_id: str
    command_id: str
    mode: Mode
    phase: Phase


class ControllerAckResponse(BaseModel):
    junction_id: str
    status: AckResponseStatus
    mode: Mode
