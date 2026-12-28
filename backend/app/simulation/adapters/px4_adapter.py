from typing import Any
from app.core.config import settings
from app.simulation.adapters.base import BaseSimulationAdapter


class PX4Adapter(BaseSimulationAdapter):
    """
    PX4 SITL / Gazebo Harmonic adapter using MAVSDK (Ubuntu 24.04 + PX4-Autopilot).
    Cleanly reports disconnected state when MAVSDK or PX4 SITL daemon is not running.
    """

    adapter_type = "PX4_SITL"

    def __init__(self) -> None:
        self._drone = None
        self.connected = False
        self.status = "DISCONNECTED"

    async def _ensure_connected(self) -> None:
        try:
            from mavsdk import System  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "mavsdk is not installed in this environment. Install mavsdk on Ubuntu 24.04 to connect to PX4 SITL."
            ) from exc

        if self._drone is None:
            self._drone = System()
            await self._drone.connect(system_address=settings.PX4_CONNECTION_URL)
            async for state in self._drone.core.connection_state():
                if state.is_connected:
                    self.connected = True
                    self.status = "CONNECTED"
                    break

    def get_status(self) -> dict[str, Any]:
        return {
            "adapter_type": self.adapter_type,
            "is_real_hardware": False,
            "connected": self.connected,
            "status": self.status,
            "connection_url": settings.PX4_CONNECTION_URL,
            "message": (
                "Connected to PX4 SITL via MAVSDK."
                if self.connected
                else "PX4 SITL adapter ready. Start PX4 SITL + Gazebo Harmonic (see docs/SIMULATION_SETUP.md) to connect."
            ),
        }

    async def start(self, mission_id: str | None = None) -> dict[str, Any]:
        await self._ensure_connected()
        await self._drone.action.arm()
        await self._drone.action.takeoff()
        self.status = "RUNNING"
        return self.get_status()

    async def pause(self) -> dict[str, Any]:
        if self._drone and self.connected:
            await self._drone.action.hold()
            self.status = "PAUSED"
        return self.get_status()

    async def resume(self) -> dict[str, Any]:
        if self._drone and self.connected:
            await self._drone.mission.start_mission()
            self.status = "RUNNING"
        return self.get_status()

    async def reset(self) -> dict[str, Any]:
        if self._drone and self.connected:
            await self._drone.action.return_to_launch()
            self.status = "IDLE"
        return self.get_status()

    async def trigger_event(self, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if self._drone and self.connected and event_type in ("COMMS_LOSS", "LOW_BATTERY"):
            await self._drone.action.return_to_launch()
        return self.get_status()


px4_adapter = PX4Adapter()
