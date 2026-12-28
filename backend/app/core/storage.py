from pathlib import Path
from uuid import uuid4

from app.core.config import settings


class LocalObjectStorage:
    """Local filesystem object storage abstraction for images, videos, and reports."""

    def __init__(self, root: Path | None = None):
        self.root = root or settings.storage_root
        for sub in ("images", "annotated", "videos", "reports", "thermal"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

    def save_bytes(self, category: str, filename: str, data: bytes) -> str:
        safe_name = f"{uuid4().hex}_{Path(filename).name}"
        rel_path = Path(category) / safe_name
        full_path = self.root / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(data)
        return str(rel_path).replace("\\", "/")

    def resolve(self, rel_path: str) -> Path:
        return (self.root / rel_path).resolve()


storage = LocalObjectStorage()
