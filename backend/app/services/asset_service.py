import math
from sqlalchemy.orm import Session

from app.models.entities import Asset, Defect


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class AssetService:
    """Spatial proximity matching and rule-based asset health scoring."""

    def find_nearest_asset(self, db: Session, lat: float, lon: float, max_distance_m: float = 500.0) -> Asset | None:
        assets = db.query(Asset).all()
        best: Asset | None = None
        best_dist = float("inf")
        for a in assets:
            d = _haversine_m(lat, lon, a.lat, a.lon)
            if d < best_dist and d <= max_distance_m:
                best_dist = d
                best = a
        return best

    def recalculate_health(self, db: Session, asset_id: str) -> Asset | None:
        """Transparent rule-based asset health scoring from active defects."""
        asset = db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            return None
        active = (
            db.query(Defect)
            .filter(Defect.asset_id == asset_id, Defect.review_status.notin_(["REJECTED", "RESOLVED"]))
            .all()
        )
        penalties = {"CRITICAL": 45.0, "MAJOR": 22.0, "MINOR": 10.0}
        score = max(0.0, 100.0 - sum(penalties.get(d.severity, 10.0) for d in active))
        asset.health_score = round(score, 1)
        if any(d.severity == "CRITICAL" for d in active):
            asset.health_status = "CRITICAL"
            asset.maintenance_priority = "CRITICAL"
        elif any(d.severity == "MAJOR" for d in active):
            asset.health_status = "MAJOR_DEFECT"
            asset.maintenance_priority = "HIGH"
        elif active:
            asset.health_status = "MINOR_DEFECT"
            asset.maintenance_priority = "MEDIUM"
        else:
            asset.health_status = "HEALTHY"
            asset.maintenance_priority = "LOW"
        db.commit()
        db.refresh(asset)
        return asset


asset_service = AssetService()
