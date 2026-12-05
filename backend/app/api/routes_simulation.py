"""Simulation control endpoints (Start, Pause, Stop, Configure)."""

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.stream_simulator import stream_simulator

router = APIRouter(prefix="/api/v1/simulation", tags=["Simulation Controls"])


class SimulationConfigRequest(BaseModel):
    interval_ms: Optional[int] = Field(default=None, ge=250, le=10000)
    batch_size: Optional[int] = Field(default=None, ge=1, le=10)


@router.get("/status")
async def get_simulation_status():
    return stream_simulator.get_state()


@router.post("/start")
async def start_simulation():
    return await stream_simulator.start()


@router.post("/pause")
async def pause_simulation():
    return await stream_simulator.pause()


@router.post("/stop")
async def stop_simulation():
    return await stream_simulator.stop()


@router.patch("/config")
async def configure_simulation(payload: SimulationConfigRequest):
    return stream_simulator.update_config(
        interval_ms=payload.interval_ms,
        batch_size=payload.batch_size,
    )
