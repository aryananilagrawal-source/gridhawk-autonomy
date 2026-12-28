from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import assets, auth, autonomy, dashboard, detection, fleet, missions, reports, safety, simulation
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import logger
from app.core.middleware import SecurityAndRateLimitMiddleware
from app.core.seed import seed_database
from app.services.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing AERO-GRID database schema and demonstration seed...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="AI-Powered Autonomous UAV System for Intelligent Infrastructure Inspection",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityAndRateLimitMiddleware, requests_per_minute=300)

API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(missions.router, prefix=API_PREFIX)
app.include_router(fleet.router, prefix=API_PREFIX)
app.include_router(detection.router, prefix=API_PREFIX)
app.include_router(autonomy.router, prefix=API_PREFIX)
app.include_router(safety.router, prefix=API_PREFIX)
app.include_router(assets.router, prefix=API_PREFIX)
app.include_router(simulation.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME, "simulation_adapter": settings.SIMULATION_ADAPTER}


async def _ws_loop(channel: str, ws: WebSocket):
    await ws_manager.connect(channel, ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, ws)


@app.websocket("/ws/telemetry/{uav_id}")
async def ws_telemetry(ws: WebSocket, uav_id: str):
    await _ws_loop(f"telemetry:{uav_id}", ws)


@app.websocket("/ws/missions/{mission_id}")
async def ws_missions(ws: WebSocket, mission_id: str):
    await _ws_loop(f"missions:{mission_id}", ws)


@app.websocket("/ws/alerts")
async def ws_alerts(ws: WebSocket):
    await _ws_loop("alerts", ws)


@app.websocket("/ws/simulation/{simulation_id}")
async def ws_simulation(ws: WebSocket, simulation_id: str):
    await _ws_loop(f"simulation:{simulation_id}", ws)
