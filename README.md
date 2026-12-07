# Factory Floor Traffic & Bay Interlock System

## 0. Overview and How to Run

This project is a traffic and bay interlock assessment implementation with a FastAPI backend, SQLite persistence through SQLAlchemy, Pydantic request/response validation, and a React operator console built with Vite. The backend accepts vehicle telemetry and operator commands, advances desired signal phases, records audit history, and provides a simulated controller acknowledgment endpoint. The frontend polls junction and audit data every second.

### Project structure

```text
project-root/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── junctions.py
│   │   │   │   ├── traffic.py
│   │   │   │   ├── controllers.py
│   │   │   │   └── audit.py
│   │   │   │
│   │   │   ├── schemas/
│   │   │   │   ├── junction.py
│   │   │   │   ├── traffic.py
│   │   │   │   ├── controller.py
│   │   │   │   └── audit.py
│   │   │   │
│   │   │   ├── dependencies.py
│   │   │   └── router.py
│   │   │
│   │   ├── application/
│   │   │   ├── use_cases/
│   │   │   │   ├── manage_junction.py
│   │   │   │   ├── control_traffic.py
│   │   │   │   ├── switch_signal.py
│   │   │   │   └── retrieve_audit.py
│   │   │   │
│   │   │   ├── services/
│   │   │   │   ├── junction_manager.py
│   │   │   │   └── controller_orchestrator.py
│   │   │   │
│   │   │   └── interfaces/
│   │   │       ├── repositories.py
│   │   │       └── controllers.py
│   │   │
│   │   ├── domain/
│   │   │   ├── models/
│   │   │   │   ├── junction.py
│   │   │   │   ├── lane.py
│   │   │   │   └── traffic_signal.py
│   │   │   │
│   │   │   ├── engine/
│   │   │   │   ├── traffic_engine.py
│   │   │   │   └── phase_calculator.py
│   │   │   │
│   │   │   ├── scheduler/
│   │   │   │   └── signal_scheduler.py
│   │   │   │
│   │   │   ├── state_machine/
│   │   │   │   └── signal_state_machine.py
│   │   │   │
│   │   │   └── exceptions.py
│   │   │
│   │   ├── infrastructure/
│   │   │   ├── persistence/
│   │   │   │   ├── database.py
│   │   │   │   ├── models/
│   │   │   │   └── repositories/
│   │   │   │
│   │   │   ├── controllers/
│   │   │   │   └── simulated_controller.py
│   │   │   │
│   │   │   └── config.py
│   │   │
│   │   ├── core/
│   │   │   ├── settings.py
│   │   │   ├── logging.py
│   │   │   └── exceptions.py
│   │   │
│   │   ├── main.py
│   │   └── __init__.py
│   │
│   ├── tests/
│   │   ├── unit/
│   │   │   ├── domain/
│   │   │   └── application/
│   │   │
│   │   ├── integration/
│   │   │   ├── persistence/
│   │   │   ├── controllers/
│   │   │   └── api/
│   │   │
│   │   ├── concurrency/
│   │   └── conftest.py
│   │
│   ├── migrations/
│   ├── requirements.txt
│   └── pytest.ini
│
├── frontend/
│   ├── public/
│   │
│   ├── src/
│   │   ├── api/
│   │   │   ├── client.js
│   │   │   ├── junctions.js
│   │   │   ├── traffic.js
│   │   │   └── audit.js
│   │   │
│   │   ├── assets/
│   │   │
│   │   ├── components/
│   │   │   ├── junction/
│   │   │   │   ├── JunctionSwitcher.jsx
│   │   │   │   └── IntersectionView.jsx
│   │   │   │
│   │   │   ├── controls/
│   │   │   │   ├── TrafficControls.jsx
│   │   │   │   └── SignalControls.jsx
│   │   │   │
│   │   │   ├── audit/
│   │   │   │   └── AuditLog.jsx
│   │   │   │
│   │   │   └── common/
│   │   │       ├── ErrorMessage.jsx
│   │   │       └── Loading.jsx
│   │   │
│   │   ├── hooks/
│   │   │   ├── usePolling.js
│   │   │   ├── useJunctions.js
│   │   │   └── useTraffic.js
│   │   │
│   │   ├── pages/
│   │   │   └── Dashboard.jsx
│   │   │
│   │   ├── utils/
│   │   │   └── formatters.js
│   │   │
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   │
│   ├── package.json
│   └── vite.config.js
│
├── docs/
│   ├── architecture.md
│   ├── api-reference.md
│   └── setup.md
│
├── .gitignore
├── .env.example
├── README.md
└── docker-compose.yml
```

### Backend

On macOS/Linux, from the repository root:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload
```

`DATABASE_URL` is optional. Its default is `sqlite:///./interlock.db`, relative to the backend working directory. To select a different SQLite file, set it before starting Uvicorn, for example:

```bash
DATABASE_URL=sqlite:///./assessment-test.db .venv/bin/uvicorn app.main:app --reload
```

Interactive API documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs); the generated schema is at [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json).

### Frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The API base defaults to `http://localhost:8000`; the frontend can override it with `VITE_API_BASE_URL`. The backend CORS configuration currently allows `http://localhost:5173`.

### Tests and build

```bash
cd backend
.venv/bin/python -m pytest -v
```

The frontend package currently defines `dev` and `build` scripts, but no frontend test script:

```bash
cd frontend
npm run build
```

## 1. Architecture & Concurrency Strategy

- **`api`** contains FastAPI routes, request/response schemas, and dependency providers. It translates HTTP requests into application service calls.
- **`application`** contains junction, command, telemetry, and controller use cases. `JunctionManager` serializes mutations and coordinates repository transactions.
- **`domain`** contains the junction models, scheduler, state machine, and `JunctionEngine`. The domain modules use Python types and the standard library only; they do not import FastAPI, SQLAlchemy, or Pydantic.
- **`infrastructure`** contains SQLAlchemy tables/repositories, SQLite audit triggers, database setup, and the simulated controller adapter.

The intended dependency direction is `api -> application -> domain`, with infrastructure implementing persistence and controller integrations around the domain. The current implementation does not fully enforce that direction: application services and `JunctionManager` import repository classes from `infrastructure`. This is recorded again under the consistency checks below.

`JunctionManager` keeps an `asyncio.Lock` for each `junction_id`. A mutation loads the snapshot, applies the operation, saves the snapshot, and commits while holding that junction's lock. Telemetry processing, its processed-event marker, and audit writes run in that transaction. Different junction IDs can be processed independently. The lock is in-memory and protects tasks in this application process; it is not a distributed or multi-worker lock.

The manager starts a background task that scans junction IDs, calls `engine.tick`, and then awaits `asyncio.sleep` for `timer_interval_seconds=0.25`. This yields to the event loop instead of blocking HTTP handlers. Controller-delay simulation also uses asynchronous waiting, with a separate controller timeout described below. Running multiple server workers would create separate timer tasks and lock maps.

## 2. Scheduling & State Machine

The scheduler scores the north/south and east/west axes in `domain/scheduler.py`:

```text
score =
    queue_size * QUEUE_SIZE_WEIGHT
  + highest_vehicle_priority * VEHICLE_PRIORITY_WEIGHT
  + wait_seconds * WAIT_TIME_WEIGHT
  + starvation_bonus
```

The constants are:

| Constant | Value | Meaning |
|---|---:|---|
| `QUEUE_SIZE_WEIGHT` | `1.0` | Multiplier for the summed queue counts on an axis |
| `VEHICLE_PRIORITY_WEIGHT` | `5.0` | Multiplier for the highest queued vehicle priority on that axis |
| `WAIT_TIME_WEIGHT` | `0.1` | Multiplier for the longest active queue wait on that axis, in seconds |
| `STARVATION_THRESHOLD_SECONDS` | `30` | Wait threshold for the starvation bonus |
| `STARVATION_BONUS` | `100.0` | Added when the axis has queued traffic and reaches the threshold |

Vehicle priorities are the integer values of `VehicleType`: employee vehicle `1`, forklift `2`, truck `3`, emergency `4`. The queue wait starts when a direction becomes non-empty and is reset when it empties. The scheduler uses the maximum priority and longest active wait across the directions in an axis. A tie resolves to north/south because it is first in `choose_next_axis`.

The ordinary transition sequence is:

1. A phase change from GREEN sets the old green direction(s) to YELLOW and starts `Phase.YELLOW`.
2. After `YELLOW_SECONDS = 5`, the desired signals become ALL_RED and the phase becomes `Phase.ALL_RED`.
3. If a target is pending, after `ALL_RED_SECONDS = 2` the target direction(s) become GREEN.

`assert_no_conflicting_greens` rejects simultaneous north/south-axis and east/west-axis greens. North and south may both be green together, as may east and west. `assert_valid_transition` checks signal changes and rejects a direct change between different non-empty green sets. The engine changes `desired_signals`; the client command schema does not accept raw signal states. `actual_signals` changes only when the simulated controller returns ACK, and therefore can differ from desired signals.

Operational policies in the code:

- **Manual commands:** `MANUAL_GREEN_REQUEST` requires a direction. A different direction requested while already in MANUAL is rejected; repeating the same direction renews the override. Requests during a clearance phase update the pending target rather than directly setting green.
- **Emergency during MANUAL:** an emergency arrival changes the mode to EMERGENCY, clears manual override fields, and selects the emergency direction. If currently GREEN, it starts the clearance sequence. Manual mode is not restored after the emergency queue clears; control returns to AUTOMATIC when no emergency remains.
- **Manual expiry:** `MANUAL_OVERRIDE_SECONDS = 60`. The background tick changes MANUAL to AUTOMATIC after expiry and clears the manual direction and expiry.
- **Controller failure:** `CONTROLLER_ACK_TIMEOUT_SECONDS = 1.0`. NACK leaves actual signals unchanged and sets DEGRADED. OFFLINE and timeout preserve actual signals, set the desired signals and phase to ALL_RED, clear pending/manual/emergency targets, and set FAIL_SAFE. ACK records the acknowledged signal snapshot; if it differs from current desired signals, mode becomes DEGRADED. A matching ACK changes DEGRADED to AUTOMATIC, but does not clear FAIL_SAFE.

The last policy is a simulated failure response; it does not verify that a physical device applied the desired ALL_RED state.

## 3. Telemetry Handling

`POST /api/telemetry/events` validates payloads with `TelemetryEventRequest`. Required values include `event_id`, `junction_id`, `vehicle_id`, `vehicle_type`, `direction`, `event_type`, non-negative `sequence_no`, and `timestamp`. Extra fields are forbidden. Invalid request shapes or values return a 4xx response (normally 422); an unknown junction returns 404.

- **Idempotency:** `processed_events.event_id` is a primary key. Repeated IDs return `duplicate: true` and do not process the event again. The key is global across junctions.
- **Ordering:** the service stores the last accepted sequence number for each vehicle in a junction. A new event with `sequence_no` less than or equal to that value is marked processed, ignored, and recorded as `OUT_OF_ORDER_EVENT_IGNORED`.
- **Queue bounds:** arrival and clear handling clamp queue counts at zero. A clear event on an empty direction therefore cannot make its queue negative.
- **Timestamp:** `timestamp` is validated and passed into the domain `Event`, but ordering uses `sequence_no`; phase timing and audit timestamps use the manager's clock.

## 4. Crash Recovery Protocol

SQLAlchemy persists the following SQLite tables:

- `junctions`: junction identity/name, desired and actual signals, queue counts and queued vehicles, queue wait start times, per-vehicle sequence numbers, mode, phase and phase timestamp, pending green directions, and manual/emergency state.
- `processed_events`: globally unique processed `event_id`, associated `junction_id`, and processing time.
- `audit_log`: audit entry ID, junction ID, action, occurrence time, and details. SQLite triggers reject UPDATE and DELETE operations on this table.

During FastAPI startup, `recover_interrupted_transitions` checks every persisted junction. It treats a YELLOW phase, or an ALL_RED phase with a pending green target, as interrupted. For those junctions it sets desired signals and phase to ALL_RED, sets the phase timestamp to startup time, clears pending green/manual/emergency state, sets mode to FAIL_SAFE, preserves `actual_signals`, and appends a `STARTUP_FAIL_SAFE_RECOVERY` audit entry in the same session. It does not send a command to a physical controller. Stable phases that do not meet that condition are left unchanged.

## 5. API Summary

All application endpoints are under `/api`. Request and response shapes are defined in `backend/app/api/schemas.py`.

| Method | Path | Purpose | Key request fields |
|---|---|---|---|
| `POST` | `/api/junctions` | Create a junction; returns 201, duplicate ID returns 409 | `junction_id`, `name` |
| `GET` | `/api/junctions` | List junctions | — |
| `GET` | `/api/junctions/{junction_id}` | Get a junction snapshot | — |
| `GET` | `/api/junctions/{junction_id}/history` | Get audit entries; optional filters | Query: `action`, `direction`, `mode` |
| `POST` | `/api/junctions/{junction_id}/commands` | Request a manual green or return to automatic | `command_type`, optional `direction`, optional `command_id` |
| `POST` | `/api/telemetry/events` | Ingest, deduplicate, and sequence-check a vehicle event | `event_id`, `junction_id`, `vehicle_id`, `vehicle_type`, `direction`, `event_type`, `sequence_no`, `timestamp` |
| `POST` | `/api/controller/ack` | Simulate controller response | `junction_id`, `status`, optional `delay_ms` |

For controller simulation, request `status` is `ACK`, `NACK`, `OFFLINE`, or `DELAYED_ACK`. `delay_ms` defaults to `1000` and is limited to 0–30000 by the schema. A delayed ACK that exceeds the one-second service timeout returns response status `TIMEOUT`. `TIMEOUT` is a response/outcome, not a request status.

FastAPI also provides `/docs` and `/openapi.json`. There is currently no HTTP endpoint for deleting a junction or explicitly recovering a FAIL_SAFE junction.

## 6. Assumptions / Questions / Requirement Issues

- Incoming `timestamp` is retained in the event model but does not determine event order or drive state-machine time. `sequence_no` and the manager clock are used for those purposes.
- The scheduler has no minimum GREEN duration or hysteresis. In AUTOMATIC mode, a timer tick can start a transition when the score-selected axis differs from the current green axis. Equal scores, including two empty axes, select north/south.
- The controller is a simulator selected by the API dependency provider. There is no MQTT, fieldbus, or physical PLC integration, and the background phase timer does not automatically dispatch each desired signal change to the adapter.
- An ACK updates actual signals to the desired snapshot captured when the simulated command was sent. If desired signals change during a delayed ACK, the acknowledged snapshot can differ from the latest desired state; the engine then marks the junction DEGRADED.
- FAIL_SAFE recovery is performed for interrupted transitions at startup only. No operator recovery command/endpoint is implemented, and an ACK alone does not clear FAIL_SAFE.
- The lock is process-local. Multiple Uvicorn workers or separate application instances do not share the same lock map or background timer coordination.
- SQLite is suitable for this assessment's local persistence, but its write concurrency and single-file deployment model are not a substitute for a multi-instance transactional database strategy.
- The frontend polls instead of using WebSockets. The API currently returns the full audit history without pagination.
- Emergency arrivals are not promoted to EMERGENCY mode when a junction is already in FAIL_SAFE; the vehicle event can still be queued.

## 7. Implementation Status & Next Steps

| Status | Area | Current implementation |
|---|---|---|
| Completed | Domain scheduling and transitions | Weighted axis scoring, 30-second starvation bonus, clearance phases, and signal invariant checks |
| Completed | Telemetry and operator API | Junction create/list/get, telemetry ingestion, commands, history filters, and validation |
| Completed | Persistence | Junction snapshots, processed event IDs, append-only audit log, and interrupted-transition startup recovery |
| Completed | Operator console | Junction switcher, desired/actual signals and queues, operator controls, controller simulation, audit filters, and 16-vehicle stress action |
| Partially implemented | Controller integration | Simulated ACK/NACK/OFFLINE/delay/timeout only; no physical controller or automatic adapter dispatch on each phase change |
| Partially implemented | Recovery | Startup recovery exists; no explicit operator-initiated FAIL_SAFE recovery path |
| Partially implemented | Frontend verification | Production build is available; `package.json` has no frontend automated test script |
| Not implemented | Deployment/security features | Authentication/authorization, multi-process locking, MQTT/device integration, and WebSocket updates |

Next steps are to define a guarded FAIL_SAFE recovery workflow, add automated frontend/API end-to-end tests, introduce an external controller adapter and delivery/retry policy, and decide on shared locking/database behavior before running multiple server instances.

## 8. AI / Tool Usage

Claude and GitHub Copilot were used as AI assistants during project development.

## Code Items to Double-Check Against This README

- Application code imports concrete infrastructure repositories, so the intended Clean Architecture dependency direction is not fully enforced.
- Controller status is currently applied through `POST /api/controller/ack`; timer-driven desired phase changes are not automatically dispatched to the simulated controller.
- OFFLINE and timeout handling sets desired signals directly to ALL_RED and resets the phase, bypassing the ordinary GREEN → YELLOW → ALL_RED clearance sequence in desired state.
- `frontend/src/api/client.js` and `frontend/src/hooks/usePolling.js` are unused TODO placeholders; the current request and polling logic is in `frontend/src/App.jsx`.
- FAIL_SAFE is sticky through the public API because there is no explicit recovery endpoint.
