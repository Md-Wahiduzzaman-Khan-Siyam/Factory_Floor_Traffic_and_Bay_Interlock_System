"""Junction creation, lookup, and audit history use cases."""

from app.application.junction_manager import JunctionManager
from app.domain.models import AuditEntry, Junction


class JunctionService:
    def __init__(self, manager: JunctionManager) -> None:
        self._manager = manager

    async def create(self, junction_id: str, name: str) -> Junction:
        return await self._manager.create_junction(
            Junction(junction_id=junction_id, name=name)
        )

    async def get(self, junction_id: str) -> Junction:
        return await self._manager.get_junction(junction_id)

    async def list_all(self) -> list[Junction]:
        return await self._manager.list_junctions()

    async def history(
        self,
        junction_id: str,
        action: str | None = None,
        direction: str | None = None,
        mode: str | None = None,
    ) -> list[AuditEntry]:
        return await self._manager.get_history(
            junction_id,
            action=action,
            direction=direction,
            mode=mode,
        )
