"""
PX4 / MAVLink Offboard Bridge Skeleton (Ubuntu 24.04 + MAVSDK / pymavlink).
This module runs independently of the web backend and communicates via UDP/MAVLink.
"""
import os


PX4_URL = os.getenv("PX4_CONNECTION_URL", "udp://:14540")


def describe_bridge() -> dict:
    return {
        "protocol": "MAVLink v2 / MAVSDK",
        "target_url": PX4_URL,
        "safety_authority": "PX4 Autopilot Flight Controller retains exclusive motor/attitude authority.",
    }
