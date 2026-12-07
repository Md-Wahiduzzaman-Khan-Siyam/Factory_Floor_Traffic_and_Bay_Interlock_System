"""Telemetry ingestion endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_telemetry_service
from app.api.schemas import TelemetryEventRequest, TelemetryEventResponse
from app.application.junction_manager import JunctionNotFound
from app.application.telemetry_service import TelemetryIngestionService
from app.domain.models import Event, VehicleType

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])


@router.post("/events", response_model=TelemetryEventResponse)
async def ingest_event(
    request: TelemetryEventRequest,
    service: TelemetryIngestionService = Depends(get_telemetry_service),
) -> TelemetryEventResponse:
    event = Event(
        event_id=request.event_id,
        junction_id=request.junction_id,
        vehicle_id=request.vehicle_id,
        vehicle_type=VehicleType[request.vehicle_type.name],
        direction=request.direction,
        event_type=request.event_type,
        sequence_no=request.sequence_no,
        timestamp=request.timestamp,
    )
    try:
        result = await service.ingest(event)
    except JunctionNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Junction '{error.args[0]}' not found",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error

    return TelemetryEventResponse(
        junction_id=result.junction_id,
        event_id=result.event_id,
        accepted=result.accepted,
        duplicate=result.duplicate,
        out_of_order=result.out_of_order,
        queue_size=result.queue_size,
    )
