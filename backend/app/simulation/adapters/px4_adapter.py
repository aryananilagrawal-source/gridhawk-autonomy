from typing import Any
from app.core.config import settings
from app.simulation.adapters.base import BaseSimulationAdapter


class PX4Adapter(BaseSimulationAdapter):
    """
    PX4 SITL / Gazebo Harmonic adapter interface.
    Requires Ubuntu 24.04 + PX4-Autopilot + Gazebo Harmonic + MAVSDK/MAVLink running on PX4_CONNECTION_URL.
    """

    adapter_type = "PX4_SITL"

    def get_status(self) -> dict[str, Any]:
        return {
            "adapter_type": self.adapter_type,
            "is_real_hardware": False,
            "connected": False,
            "connection_url": settings.PX4_CONNECTION_URL,
            "message": "PX4 SITL adapter ready. Start PX4 SITL + Gazebo Harmonic (see docs/SIMULATION_SETUP.md) to connect.",
        }

    async def start(self, mission_id: str | None = None) -> dict[str, Any]:
        raise RuntimeError("PX4 SITL daemon is not reachable on " + settings.PX4_CONNECTION_URL)

    async def pause(self) -> dict[str, Any]:
        return self.get_status()

    async def resume(self) -> dict[str, Any]:
        return self.get_status()

    async def reset(self) -> dict[str, Any]:
        return self.get_status()

    async def trigger_event(self, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.get_status()


px4_adapter = PX4Adapter()
