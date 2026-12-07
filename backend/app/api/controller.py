"""Controller acknowledgment simulation endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_controller_service
from app.api.schemas import (
    AckResponseStatus,
    AckSimulationStatus,
    ControllerAckRequest,
    ControllerAckResponse,
)
from app.application.controller_service import ControllerService
from app.application.junction_manager import JunctionNotFound
from app.domain.models import ControllerAckStatus

router = APIRouter(prefix="/api/controller", tags=["controller"])


@router.post("/ack", response_model=ControllerAckResponse)
async def acknowledge_controller(
    request: ControllerAckRequest,
    service: ControllerService = Depends(get_controller_service),
) -> ControllerAckResponse:
    delayed = request.status is AckSimulationStatus.DELAYED_ACK
    status_value = (
        ControllerAckStatus.ACK
        if delayed
        else ControllerAckStatus(request.status.value)
    )
    try:
        result = await service.simulate_ack(
            request.junction_id,
            status_value,
            delay_ms=request.delay_ms if delayed else 0,
        )
    except JunctionNotFound as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Junction '{error.args[0]}' not found",
        ) from error

    return ControllerAckResponse(
        junction_id=request.junction_id,
        status=(
            AckResponseStatus.DELAYED_ACK
            if delayed and result.status is ControllerAckStatus.ACK
            else AckResponseStatus(result.status.value)
        ),
        mode=result.mode,
    )
