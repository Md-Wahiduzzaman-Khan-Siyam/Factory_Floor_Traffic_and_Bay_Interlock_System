"""One asyncio.Lock (or command queue) PER junction -> serialises all mutations (concurrency strategy)."""
import asyncio

class JunctionManager:
    def __init__(self, engine, repo, controller):
        self._locks: dict[str, asyncio.Lock] = {}
    async def run(self, junction_id, fn): ...   # acquire lock -> load -> fn -> persist -> release
    async def start_timers(self): ...           # background task: calls engine.tick() periodically
