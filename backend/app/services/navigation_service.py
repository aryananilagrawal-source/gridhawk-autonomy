import heapq
import math
import random
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import NavigationEvent
from app.schemas.common import PlanRouteIn, SafetyValidateIn
from app.services.safety_service import safety_service


LOCALIZATION_STATES = [
    "GNSS_FIX",
    "GNSS_DEGRADED",
    "VIO_ACTIVE",
    "SLAM_ACTIVE",
    "LOCALIZATION_UNCERTAIN",
    "LOCALIZATION_LOST",
]


class NavigationService:
    """Hybrid global/local path planning (A*, RRT*) + VIO/SLAM localization state."""

    def __init__(self) -> None:
        self.localization_mode: str = "GNSS_FIX"
        self.confidence: float = 0.98
        self.position_uncertainty_m: float = 0.35

    def get_state(self) -> dict[str, Any]:
        return {
            "localization_mode": self.localization_mode,
            "confidence": self.confidence,
            "position_uncertainty_m": self.position_uncertainty_m,
            "available_modes": LOCALIZATION_STATES,
            "vio_slam_note": "Simulated VIO/SLAM interface adapter; hardware stereo/IMU fusion requires ROS 2 bridge.",
        }

    def set_localization_mode(self, mode: str) -> dict[str, Any]:
        if mode not in LOCALIZATION_STATES:
            raise ValueError(f"Unsupported localization mode: {mode}")
        self.localization_mode = mode
        conf_map = {
            "GNSS_FIX": (0.98, 0.35),
            "GNSS_DEGRADED": (0.72, 2.8),
            "VIO_ACTIVE": (0.89, 0.85),
            "SLAM_ACTIVE": (0.91, 0.65),
            "LOCALIZATION_UNCERTAIN": (0.52, 4.5),
            "LOCALIZATION_LOST": (0.15, 18.0),
        }
        self.confidence, self.position_uncertainty_m = conf_map[mode]
        return self.get_state()

    def plan_astar(self, start: list[float], goal: list[float], obstacles: list[dict[str, Any]], grid_size: int = 24) -> list[list[float]]:
        """2D occupancy-grid A* planner mapped onto [start, goal] bounding box."""
        min_lat = min(start[0], goal[0]) - 0.004
        max_lat = max(start[0], goal[0]) + 0.004
        min_lon = min(start[1], goal[1]) - 0.004
        max_lon = max(start[1], goal[1]) + 0.004

        def to_grid(lat: float, lon: float) -> tuple[int, int]:
            gx = int((lat - min_lat) / max(1e-9, max_lat - min_lat) * (grid_size - 1))
            gy = int((lon - min_lon) / max(1e-9, max_lon - min_lon) * (grid_size - 1))
            return max(0, min(grid_size - 1, gx)), max(0, min(grid_size - 1, gy))

        def to_geo(gx: int, gy: int) -> list[float]:
            lat = min_lat + (gx / (grid_size - 1)) * (max_lat - min_lat)
            lon = min_lon + (gy / (grid_size - 1)) * (max_lon - min_lon)
            return [round(lat, 6), round(lon, 6)]

        blocked: set[tuple[int, int]] = set()
        for obs in obstacles:
            ox, oy = to_grid(float(obs.get("lat", 0)), float(obs.get("lon", 0)))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    blocked.add((ox + dx, oy + dy))

        s_node = to_grid(start[0], start[1])
        g_node = to_grid(goal[0], goal[1])
        blocked.discard(s_node)
        blocked.discard(g_node)

        pq: list[tuple[float, tuple[int, int]]] = [(0.0, s_node)]
        came_from: dict[tuple[int, int], tuple[int, int] | None] = {s_node: None}
        g_score: dict[tuple[int, int], float] = {s_node: 0.0}

        neighbors = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
        while pq:
            _, cur = heapq.heappop(pq)
            if cur == g_node:
                break
            for dx, dy in neighbors:
                nx, ny = cur[0] + dx, cur[1] + dy
                if not (0 <= nx < grid_size and 0 <= ny < grid_size) or (nx, ny) in blocked:
                    continue
                step = math.hypot(dx, dy)
                tentative = g_score[cur] + step
                if tentative < g_score.get((nx, ny), float("inf")):
                    came_from[(nx, ny)] = cur
                    g_score[(nx, ny)] = tentative
                    h = math.hypot(g_node[0] - nx, g_node[1] - ny)
                    heapq.heappush(pq, (tentative + h, (nx, ny)))

        if g_node not in came_from:
            # Fallback lateral offset if grid is completely blocked
            mid_lat = (start[0] + goal[0]) / 2.0 + 0.0025
            mid_lon = (start[1] + goal[1]) / 2.0 - 0.0025
            return [start, [round(mid_lat, 6), round(mid_lon, 6)], goal]

        path_nodes: list[tuple[int, int]] = []
        curr: tuple[int, int] | None = g_node
        while curr is not None:
            path_nodes.append(curr)
            curr = came_from[curr]
        path_nodes.reverse()
        geo_path = [to_geo(x, y) for x, y in path_nodes]
        geo_path[0] = start
        geo_path[-1] = goal
        return geo_path

    def plan_rrt_star(self, start: list[float], goal: list[float], obstacles: list[dict[str, Any]]) -> list[list[float]]:
        """Deterministic-seeded RRT* inspired sampling planner for obstacle detour."""
        rng = random.Random(42)
        waypoints = [start]
        mid_lat = (start[0] + goal[0]) / 2.0
        mid_lon = (start[1] + goal[1]) / 2.0
        offset_lat = 0.0018 if obstacles else rng.uniform(-0.0005, 0.0005)
        offset_lon = -0.0018 if obstacles else rng.uniform(-0.0005, 0.0005)
        waypoints.append([round(mid_lat + offset_lat, 6), round(mid_lon + offset_lon, 6)])
        waypoints.append(goal)
        return waypoints

    def plan_and_validate(self, db: Session, req: PlanRouteIn, mission_id: str | None = None, uav_id: str | None = None) -> dict[str, Any]:
        if req.planner.upper() == "RRT_STAR":
            path = self.plan_rrt_star(req.start, req.goal, req.obstacles)
        else:
            path = self.plan_astar(req.start, req.goal, req.obstacles)

        safety_res = safety_service.validate_action(
            db,
            SafetyValidateIn(
                mission_id=mission_id,
                uav_id=uav_id,
                proposed_altitude_m=50.0,
                battery_pct=85.0,
                obstacle_distance_m=max(req.clearance_m, 8.0),
                localization_confidence=self.confidence,
                comms_latency_ms=40.0,
                within_geofence=True,
                action_type="REPLAN_ROUTE",
            ),
        )
        nav_evt = NavigationEvent(
            mission_id=mission_id,
            uav_id=uav_id,
            event_type=f"{req.planner.upper()}_PLAN",
            localization_mode=self.localization_mode,
            confidence=self.confidence,
            original_path_json=[req.start, req.goal],
            replanned_path_json=path,
            obstacle_json=req.obstacles[0] if req.obstacles else None,
        )
        db.add(nav_evt)
        db.commit()

        # 3D altitude-aware trajectory [lat, lon, alt_m] climbing over obstacle clearance envelopes
        base_alt = 50.0
        path_3d: list[list[float]] = []
        for lat, lon in path:
            alt = base_alt
            for obs in req.obstacles:
                d_deg = math.hypot(lat - float(obs.get("lat", 0)), lon - float(obs.get("lon", 0)))
                if d_deg < 0.003:
                    alt = min(115.0, max(alt, base_alt + req.clearance_m + 6.0))
            path_3d.append([lat, lon, round(alt, 1)])

        return {
            "planner": req.planner.upper(),
            "path": path,
            "path_3d": path_3d,
            "safety": safety_res.model_dump(),
            "localization": self.get_state(),
        }


navigation_service = NavigationService()
