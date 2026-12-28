# ROS 2 Jazzy Workspace (`robotics/ros2_ws`)

Intended for Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic + PX4 SITL (`uxrce_dds_client`).
Provides topic contracts for:
- `/fmu/out/vehicle_local_position`
- `/camera/rgb/image_raw`
- `/vio/odometry` (GPS-denied localization fallback)
- `/planner/local_trajectory` (validated by backend `SafetyService`)
