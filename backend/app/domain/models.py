"""Domain models. NO imports from fastapi / sqlalchemy / pydantic here."""
from dataclasses import dataclass, field
from enum import Enum

class Direction(str, Enum):
    NORTH = "NORTH"; SOUTH = "SOUTH"; EAST = "EAST"; WEST = "WEST"

class SignalState(str, Enum):
    GREEN = "GREEN"; YELLOW = "YELLOW"; RED = "RED"; ALL_RED = "ALL_RED"

class Mode(str, Enum):
    AUTOMATIC = "AUTOMATIC"; MANUAL = "MANUAL"; EMERGENCY = "EMERGENCY"; DEGRADED = "DEGRADED"

class VehicleType(int, Enum):  # higher = more priority
    EMPLOYEE_VEHICLE = 1; FORKLIFT = 2; TRUCK = 3; EMERGENCY = 4

# TODO: Junction (id, name, mode, desired_signals, actual_signals, queues, phase, phase_started_at, ...)
# TODO: TelemetryEvent, Command, AuditEntry
