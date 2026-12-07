"""Operator command application service."""

from dataclasses import dataclass
from uuid import uuid4

from sqlalchemy.orm import Session

from app.application.junction_manager import JunctionManager
from app.domain.models import Command, CommandType, Direction, Junction, Mode, Phase
from app.infrastructure.repositories import AuditRepository


@dataclass(frozen=True)
class CommandResult:
    command_id: str
    mode: Mode
    phase: Phase


class CommandService:
    def __init__(self, manager: JunctionManager) -> None:
        self._manager = manager

    async def execute(
        self,
        junction_id: str,
        command_type: CommandType,
        direction: Direction | None,
        command_id: str | None = None,
    ) -> CommandResult:
        command_id = command_id or str(uuid4())

        def apply_command(junction: Junction, session: Session) -> CommandResult:
            now = self._manager.now()
            command = Command(
                command_id=command_id,
                junction_id=junction_id,
                command_type=command_type,
                requested_at=now,
                direction=direction,
            )
            audit_entries = self._manager.engine.handle_command(
                junction, command, now
            )
            AuditRepository(session).append_many(audit_entries)
            return CommandResult(
                command_id=command_id,
                mode=junction.mode,
                phase=junction.phase,
            )

        return await self._manager.run(junction_id, apply_command)
