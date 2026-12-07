from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import controller, junctions, telemetry
from app.application.controller_service import ControllerService
from app.application.junction_manager import JunctionManager
from app.domain.engine import JunctionEngine
from app.infrastructure.db import Base
from app.infrastructure.controller_adapter import SimulatedController


def build_client(
    controller_timeout_seconds: float = 1.0,
) -> tuple[TestClient, object, JunctionManager]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)
    manager = JunctionManager(JunctionEngine(), session_factory)
    app = FastAPI()
    app.state.junction_manager = manager
    app.dependency_overrides[controller.get_controller_service] = lambda: (
        ControllerService(
            manager,
            SimulatedController(),
            timeout_seconds=controller_timeout_seconds,
        )
    )
    app.include_router(telemetry.router)
    app.include_router(junctions.router)
    app.include_router(controller.router)
    return TestClient(app), test_engine, manager


def test_assessment_api_routes_validate_and_process_requests() -> None:
    client, test_engine, _ = build_client()
    try:
        created = client.post(
            "/api/junctions",
            json={"junction_id": "j-1", "name": "Junction 1"},
        )
        assert created.status_code == 201
        assert created.json()["junction_id"] == "j-1"
        assert client.get("/api/junctions").status_code == 200

        payload = {
            "event_id": "event-2",
            "junction_id": "j-1",
            "vehicle_id": "truck-1",
            "vehicle_type": "TRUCK",
            "direction": "NORTH",
            "event_type": "VEHICLE_ARRIVED",
            "sequence_no": 2,
            "timestamp": "2026-01-01T12:00:00",
        }
        accepted = client.post("/api/telemetry/events", json=payload)
        assert accepted.status_code == 200
        assert accepted.json()["accepted"] is True
        assert client.post("/api/telemetry/events", json=payload).json()[
            "duplicate"
        ]

        stale = {**payload, "event_id": "event-1", "sequence_no": 1}
        stale["event_type"] = "VEHICLE_CLEARED"
        ignored = client.post("/api/telemetry/events", json=stale)
        assert ignored.status_code == 200
        assert ignored.json()["out_of_order"] is True
        assert ignored.json()["queue_size"] == 1
        history = client.get(
            "/api/junctions/j-1/history",
            params={"direction": "NORTH"},
        )
        assert history.status_code == 200
        assert any(
            item["action"] == "OUT_OF_ORDER_EVENT_IGNORED"
            for item in history.json()
        )

        command = client.post(
            "/api/junctions/j-1/commands",
            json={
                "command_type": "MANUAL_GREEN_REQUEST",
                "direction": "NORTH",
            },
        )
        assert command.status_code == 200
        assert command.json()["mode"] == "MANUAL"

        ack = client.post(
            "/api/controller/ack",
            json={"junction_id": "j-1", "status": "NACK"},
        )
        assert ack.status_code == 200
        assert ack.json()["mode"] == "DEGRADED"

        delayed_ack = client.post(
            "/api/controller/ack",
            json={
                "junction_id": "j-1",
                "status": "DELAYED_ACK",
                "delay_ms": 1,
            },
        )
        assert delayed_ack.status_code == 200
        assert delayed_ack.json()["status"] == "DELAYED_ACK"

        offline = client.post(
            "/api/controller/ack",
            json={"junction_id": "j-1", "status": "OFFLINE"},
        )
        assert offline.status_code == 200
        assert offline.json()["mode"] == "FAIL_SAFE"
    finally:
        client.close()
        test_engine.dispose()


def test_invalid_telemetry_and_unknown_junction_are_rejected() -> None:
    client, test_engine, _ = build_client()
    try:
        malformed = client.post(
            "/api/telemetry/events",
            json={"event_id": "", "junction_id": "unknown"},
        )
        assert malformed.status_code == 422

        unknown = client.post(
            "/api/telemetry/events",
            json={
                "event_id": "e-1",
                "junction_id": "unknown",
                "vehicle_id": "v-1",
                "vehicle_type": "FORKLIFT",
                "direction": "WEST",
                "event_type": "VEHICLE_ARRIVED",
                "sequence_no": 0,
                "timestamp": "2026-01-01T12:00:00",
            },
        )
        assert unknown.status_code == 404
    finally:
        client.close()
        test_engine.dispose()


def test_delayed_controller_ack_times_out_to_fail_safe() -> None:
    client, test_engine, _ = build_client(controller_timeout_seconds=0.01)
    try:
        assert client.post(
            "/api/junctions",
            json={"junction_id": "j-timeout", "name": "Timeout test"},
        ).status_code == 201

        response = client.post(
            "/api/controller/ack",
            json={
                "junction_id": "j-timeout",
                "status": "DELAYED_ACK",
                "delay_ms": 100,
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "TIMEOUT"
        assert response.json()["mode"] == "FAIL_SAFE"
    finally:
        client.close()
        test_engine.dispose()
