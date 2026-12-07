"""Junction management, commands, and audit history endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_command_service, get_junction_service
from app.api.schemas import (
    AuditEntryResponse,
    CommandRequest,
    CommandResponse,
    CreateJunctionRequest,
    JunctionResponse,
)
from app.application.command_service import CommandService
from app.application.junction_manager import (
    JunctionAlreadyExists,
    JunctionNotFound,
)
from app.application.junction_service import JunctionService
from app.domain.engine import CommandRejected
from app.domain.models import Direction, Junction, Mode

router = APIRouter(prefix="/api/junctions", tags=["junctions"])


@router.post(
    "",
    response_model=JunctionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_junction(
    request: CreateJunctionRequest,
    service: JunctionService = Depends(get_junction_service),
) -> JunctionResponse:
    try:
        junction = await service.create(request.junction_id, request.name)
    except JunctionAlreadyExists as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Junction '{error.args[0]}' already exists",
        ) from error
    return _junction_response(junction)


@router.get("", response_model=list[JunctionResponse])
async def list_junctions(
    service: JunctionService = Depends(get_junction_service),
) -> list[JunctionResponse]:
    junctions = await service.list_all()
    return [_junction_response(junction) for junction in junctions]


@router.get("/{junction_id}", response_model=JunctionResponse)
async def get_junction(
    junction_id: str,
    service: JunctionService = Depends(get_junction_service),
) -> JunctionResponse:
    try:
        junction = await service.get(junction_id)
    except JunctionNotFound as error:
        raise _not_found(junction_id) from error
    return _junction_response(junction)


@router.get("/{junction_id}/history", response_model=list[AuditEntryResponse])
async def get_junction_history(
    junction_id: str,
    action: str | None = Query(default=None, min_length=1),
    direction: Direction | None = None,
    mode: Mode | None = None,
    service: JunctionService = Depends(get_junction_service),
) -> list[AuditEntryResponse]:
    try:
        entries = await service.history(
            junction_id,
            action=action,
            direction=direction.value if direction else None,
            mode=mode.value if mode else None,
        )
    except JunctionNotFound as error:
        raise _not_found(junction_id) from error
    return [
        AuditEntryResponse(
            entry_id=entry.entry_id,
            junction_id=entry.junction_id,
            action=entry.action,
            occurred_at=entry.occurred_at,
            details=entry.details,
        )
        for entry in entries
    ]


@router.post(
    "/{junction_id}/commands",
    response_model=CommandResponse,
)
async def submit_command(
    junction_id: str,
    request: CommandRequest,
    service: CommandService = Depends(get_command_service),
) -> CommandResponse:
    try:
        result = await service.execute(
            junction_id=junction_id,
            command_type=request.command_type,
            direction=request.direction,
            command_id=request.command_id,
        )
    except JunctionNotFound as error:
        raise _not_found(junction_id) from error
    except CommandRejected as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return CommandResponse(
        junction_id=junction_id,
        command_id=result.command_id,
        mode=result.mode,
        phase=result.phase,
    )


def _junction_response(junction: Junction) -> JunctionResponse:
    return JunctionResponse(
        junction_id=junction.junction_id,
        name=junction.name,
        desired_signals=junction.desired_signals,
        actual_signals=junction.actual_signals,
        queues=junction.queues,
        mode=junction.mode,
        phase=junction.phase,
        phase_started_at=junction.phase_started_at,
        next_green_directions=junction.next_green_directions,
    )


def _not_found(junction_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Junction '{junction_id}' not found",
    )
