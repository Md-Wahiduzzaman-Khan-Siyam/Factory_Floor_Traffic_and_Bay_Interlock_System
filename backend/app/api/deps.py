"""FastAPI dependency providers for application services."""

from fastapi import Depends, HTTPException, Request, status

from app.application.command_service import CommandService
from app.application.controller_service import ControllerService
from app.application.junction_manager import JunctionManager
from app.application.junction_service import JunctionService
from app.application.telemetry_service import TelemetryIngestionService
from app.infrastructure.controller_adapter import SimulatedController


def get_junction_manager(request: Request) -> JunctionManager:
    manager = getattr(request.app.state, "junction_manager", None)
    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Junction services are not ready",
        )
    return manager


def get_telemetry_service(
    manager: JunctionManager = Depends(get_junction_manager),
) -> TelemetryIngestionService:
    return TelemetryIngestionService(manager)


def get_command_service(
    manager: JunctionManager = Depends(get_junction_manager),
) -> CommandService:
    return CommandService(manager)


def get_controller_service(
    manager: JunctionManager = Depends(get_junction_manager),
) -> ControllerService:
    return ControllerService(manager, SimulatedController())


def get_junction_service(
    manager: JunctionManager = Depends(get_junction_manager),
) -> JunctionService:
    return JunctionService(manager)
