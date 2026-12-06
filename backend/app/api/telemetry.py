"""POST /api/telemetry/events"""
from fastapi import APIRouter
router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])
