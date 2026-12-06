"""App wiring: create app, CORS, routers, startup (init DB, crash recovery, start timers)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import telemetry, junctions, controller

app = FastAPI(title="Factory Floor Traffic & Bay Interlock")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.include_router(telemetry.router)
app.include_router(junctions.router)
app.include_router(controller.router)

@app.on_event("startup")
async def startup():
    # TODO: init DB, load junctions, recover mid-transition state (-> ALL_RED/FAIL_SAFE), start timers
    pass
