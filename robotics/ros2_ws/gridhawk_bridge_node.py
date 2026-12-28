"""
ROS 2 Jazzy Bridge Node for GridHawk Autonomy (Ubuntu 24.04 + PX4 + Gazebo Harmonic).
Subscribes to PX4 local position, VIO odometry, and RGB camera topics and forwards
normalized state updates to the FastAPI backend.
"""
import os
import json
import urllib.request

BACKEND_URL = os.getenv("GRIDHAWK_BACKEND_URL", "http://127.0.0.1:8000/api/v1")


def main() -> None:
    try:
        import rclpy
        from rclpy.node import Node
        from nav_msgs.msg import Odometry
    except ImportError as exc:
        raise SystemExit(
            "ROS 2 Jazzy (rclpy) not found. Run this node inside Ubuntu 24.04 ROS 2 Jazzy environment."
        ) from exc

    class GridHawkBridgeNode(Node):
        def __init__(self) -> None:
            super().__init__("gridhawk_bridge_node")
            self.vio_sub = self.create_subscription(Odometry, "/vio/odometry", self.on_vio, 10)
            self.get_logger().info(f"GridHawk ROS 2 Bridge active -> {BACKEND_URL}")

        def on_vio(self, msg: Odometry) -> None:
            cov = float(msg.pose.covariance[0]) if msg.pose.covariance else 0.5
            mode = "VIO_ACTIVE" if cov < 2.0 else "LOCALIZATION_UNCERTAIN"
            req = urllib.request.Request(
                f"{BACKEND_URL}/autonomy/localization-mode",
                data=json.dumps({"mode": mode}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                urllib.request.urlopen(req, timeout=1.0)
            except Exception as err:
                self.get_logger().warning(f"Backend sync failed: {err}")

    rclpy.init()
    node = GridHawkBridgeNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
