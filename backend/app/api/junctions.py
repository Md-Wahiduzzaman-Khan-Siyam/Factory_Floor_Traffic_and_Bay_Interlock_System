"""POST /api/junctions, GET /api/junctions, GET /api/junctions/{id}, GET /api/junctions/{id}/history, POST /api/junctions/{id}/commands"""
from fastapi import APIRouter
router = APIRouter(prefix="/api/junctions", tags=["junctions"])
