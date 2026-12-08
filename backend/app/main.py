"""FastAPI application entrypoint with REST routers and live WebSocket stream."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_analytics import router as analytics_router
from app.api.routes_health import router as health_router
from app.api.routes_investigations import router as investigations_router
from app.api.routes_overview import router as overview_router
from app.api.routes_risk import router as risk_router
from app.api.routes_simulation import router as simulation_router
from app.api.routes_transactions import router as transactions_router
from app.config.logging_config import configure_logging, get_logger
from app.config.settings import PROJECT_ROOT, get_settings
from app.database.session import initialize_database
from app.services.stream_simulator import stream_simulator
from app.websocket.manager import ws_manager

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger("main")


def _background_seed(tx_count: int) -> None:
    try:
        from app.services.ingestion_pipeline import run_historical_ingestion

        run_historical_ingestion(tx_count=tx_count)
    except Exception as exc:
        logger.error("Background auto-seed failed: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize schema on startup, optionally seed empty cloud DB in background, and stop simulator on shutdown."""
    try:
        dialect = initialize_database(PROJECT_ROOT)
        logger.info("FinanceFlow API started (database dialect=%s)", dialect)
        if settings.auto_seed_if_empty:
            asyncio.create_task(asyncio.to_thread(_background_seed, settings.auto_seed_tx_count))
    except Exception as exc:
        logger.error("Database initialization failed during startup: %s", exc)
    yield
    await stream_simulator.stop()
    logger.info("FinanceFlow API shut down cleanly")


app = FastAPI(
    title="FinanceFlow — Real-Time Financial Transaction Intelligence API",
    description=(
        "Production-inspired banking transaction monitoring, SQL analytics, "
        "explainable risk scoring, and investigation workflow API. "
        "All data is 100% synthetic."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

cors_origins = settings.cors_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(overview_router)
app.include_router(transactions_router)
app.include_router(analytics_router)
app.include_router(risk_router)
app.include_router(investigations_router)
app.include_router(simulation_router)
app.include_router(health_router)


@app.get("/api")
def api_root():
    return {
        "service": "FinanceFlow API",
        "docs_url": "/docs",
        "health_url": "/api/v1/health",
        "is_simulated": True,
    }


FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {
        "service": "FinanceFlow API",
        "docs_url": "/docs",
        "health_url": "/api/v1/health",
        "is_simulated": True,
    }


@app.websocket("/ws/transactions")
async def transactions_websocket(websocket: WebSocket):
    """Stream simulated transactions and simulation state updates in real time."""
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "type": "connection_established",
                "is_simulated": True,
                "simulator": stream_simulator.get_state(),
            }
        )
        while True:
            # Keep socket alive and handle optional client pings
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception:
        await ws_manager.disconnect(websocket)
