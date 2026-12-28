from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AERO-GRID Autonomous UAV Platform"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "aerogrid-dev-secret-key-change-in-production-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    DATABASE_URL: str = "sqlite:///./aero_grid.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    LOCAL_STORAGE_PATH: str = "./storage"
    AI_ADAPTER_MODE: str = "demo_fallback"
    YOLO_MODEL_PATH: str = "../ai-engine/models/weights/powerline_yolov8n.pt"
    AI_DEFAULT_CONFIDENCE: float = 0.45

    SIMULATION_ADAPTER: str = "mock"
    PX4_CONNECTION_URL: str = "udp://:14540"
    ROS2_BRIDGE_ENABLED: bool = False

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @property
    def storage_root(self) -> Path:
        path = Path(self.LOCAL_STORAGE_PATH).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
