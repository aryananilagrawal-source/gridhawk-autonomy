from abc import ABC, abstractmethod
from typing import Any


class BaseSimulationAdapter(ABC):
    adapter_type: str = "BASE"

    @abstractmethod
    def get_status(self) -> dict[str, Any]:
        pass

    @abstractmethod
    async def start(self, mission_id: str | None = None) -> dict[str, Any]:
        pass

    @abstractmethod
    async def pause(self) -> dict[str, Any]:
        pass

    @abstractmethod
    async def resume(self) -> dict[str, Any]:
        pass

    @abstractmethod
    async def reset(self) -> dict[str, Any]:
        pass

    @abstractmethod
    async def trigger_event(self, event_type: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        pass
