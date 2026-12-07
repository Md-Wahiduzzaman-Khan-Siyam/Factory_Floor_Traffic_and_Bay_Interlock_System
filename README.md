# Factory Floor Traffic & Bay Interlock System

## 1. Architecture & Concurrency Strategy
## 2. Scheduling & State Machine

The scheduler scores each axis as:

`queue_size × 1.0 + highest_vehicle_priority × 5.0 + oldest_wait_seconds × 0.1 + starvation_bonus`

The starvation bonus is 100 points once the oldest queued vehicle has waited at least 30 seconds. Vehicle priorities are employee vehicle (1), forklift (2), truck (3), and emergency (4). Ties resolve to north/south.

The engine advances only one signal phase per tick and preserves the 5-second yellow and 2-second all-red clearance intervals.
## 3. Crash Recovery Protocol
## 4. Assumptions / Questions / Requirement Issues

- An emergency request preempts manual mode immediately and follows yellow → all-red → green. Manual mode is not restored when the emergency clears; control returns to automatic.
- While manual mode is active, a request for a different direction is rejected. Repeating the same direction renews its override.
- Manual overrides expire 60 seconds after acceptance and return the junction to automatic scheduling.
## 5. Implementation Status & Next Steps
## 6. AI / Tool Usage

## Run
    cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
    cd frontend && npm install && npm run dev
