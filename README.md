# Factory Floor Traffic & Bay Interlock System

## 1. Architecture & Concurrency Strategy

The backend follows `api -> application -> domain`, with `infrastructure -> domain`. FastAPI and Pydantic are kept in `api/`; SQLAlchemy is kept in `infrastructure/`; the domain contains the traffic models, scheduler, and state machine.

`JunctionManager` owns one `asyncio.Lock` per `junction_id`. A mutation loads the junction snapshot, applies its operation, and commits the snapshot and related audit entries in one transaction while holding that junction's lock. The timer runs `engine.tick` for each junction and sleeps in the application layer, not in the domain.

The simulated controller accepts `ACK`, `NACK`, `OFFLINE`, and delayed ACK requests. ACK updates `actual_signals` to the acknowledged desired snapshot. NACK leaves actual signals unchanged and marks the junction `DEGRADED`; OFFLINE or an ACK exceeding the one-second timeout enters `FAIL_SAFE`, requests ALL_RED, and preserves the last known actual signals. A timed-out delayed ACK returns `TIMEOUT`.

The API currently provides:

- `POST /api/junctions`, `GET /api/junctions`, and `GET /api/junctions/{junction_id}`
- `GET /api/junctions/{junction_id}/history` with optional action, direction, and mode filters
- `POST /api/junctions/{junction_id}/commands`
- `POST /api/telemetry/events`
- `POST /api/controller/ack` for controller acknowledgment simulation

Telemetry is deduplicated by `event_id`. For each vehicle, events with a `sequence_no` less than or equal to its last accepted sequence are ignored and audited as out of order.

## 2. Scheduling & State Machine

The scheduler scores each axis as:

`queue_size × 1.0 + highest_vehicle_priority × 5.0 + oldest_wait_seconds × 0.1 + starvation_bonus`

The starvation bonus is 100 points once the oldest queued vehicle has waited at least 30 seconds. Vehicle priorities are employee vehicle (1), forklift (2), truck (3), and emergency (4). Ties resolve to north/south.

The engine advances only one signal phase per tick and preserves the 5-second yellow and 2-second all-red clearance intervals.
## 3. Crash Recovery Protocol

SQLite stores each junction snapshot, processed event IDs, and append-only audit entries. At startup, a persisted YELLOW phase or ALL_RED phase with a pending green target is treated as an interrupted transition: desired signals are reset to ALL_RED, the phase is set to ALL_RED, pending targets and operator overrides are cleared, and the mode becomes FAIL_SAFE. A recovery audit entry is committed with the snapshot. The last known actual signals are preserved because the application cannot assume a physical controller accepted an all-red command while it was offline. Fail-safe junctions reject operator commands and require explicit recovery before resuming.
## 4. Assumptions / Questions / Requirement Issues

- An emergency request preempts manual mode immediately and follows yellow → all-red → green. Manual mode is not restored when the emergency clears; control returns to automatic.
- While manual mode is active, a request for a different direction is rejected. Repeating the same direction renews its override.
- Manual overrides expire 60 seconds after acceptance and return the junction to automatic scheduling.
## 5. Implementation Status & Next Steps

The backend service/API layer is implemented, including transactional per-junction serialization, timer-driven phase advancement, telemetry deduplication and ordering, command handling, audit history, and controller acknowledgment simulation. The backend test suite covers state transitions, persistence and recovery, API behavior, and concurrent event ingestion.

The React operator console polls junction snapshots and audit history every second. It supports junction selection/creation, signal and queue monitoring, telemetry arrivals, emergency and manual commands, simulated controller acknowledgments, filtered audit history, and a 16-vehicle concurrency exercise.

## 6. AI / Tool Usage

## Run
    cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
    cd frontend && npm install && npm run dev
