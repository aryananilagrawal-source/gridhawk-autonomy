# Database Schema — AERO-GRID

Supports PostgreSQL 16 + PostGIS 3.4 (production/Docker) and SQLite (zero-config local development/testing). All primary keys use UUID strings (`CHAR(36)` / PostgreSQL `UUID`), and operational entities include `created_at` / `updated_at` UTC timestamps.

## Core Entities (20 Normalized Tables)

1. `users`: `id`, `email`, `full_name`, `hashed_password`, `role` (`ADMIN|OPERATOR|ANALYST|VIEWER`), `is_active`, `created_at`.
2. `uavs`: `id`, `callsign`, `name`, `model`, `uav_type`, `battery_capacity_mah`, `max_flight_duration_min`, `status`, `current_lat`, `current_lon`, `current_alt`, `last_heartbeat`, `last_maintenance_at`.
3. `corridors`: `id`, `name`, `description`, `length_km`, `start_lat`, `start_lon`, `end_lat`, `end_lon`, `geometry_wkt` (PostGIS-compatible).
4. `assets`: `id`, `corridor_id` (FK), `asset_code`, `name`, `category` (`TOWER|LINE_SEGMENT|INSULATOR|CONDUCTOR|SUBSTATION`), `lat`, `lon`, `elevation_m`, `health_status`, `health_score`, `maintenance_priority`, `last_inspection_at`, `metadata_json`.
5. `missions`: `id`, `name`, `description`, `uav_id` (FK), `corridor_id` (FK), `status`, `priority`, `inspection_altitude_m`, `max_velocity_ms`, `battery_reserve_pct`, `obstacle_clearance_m`, `rth_lat`, `rth_lon`, `boundary_json`, `validation_status`, `validation_errors_json`, `progress_pct`, `started_at`, `completed_at`.
6. `mission_waypoints`: `id`, `mission_id` (FK), `sequence_index`, `lat`, `lon`, `altitude_m`, `action_type`, `target_asset_id` (FK nullable).
7. `mission_events`: `id`, `mission_id` (FK), `event_type`, `severity`, `message`, `payload_json`, `timestamp`.
8. `telemetry_records`: `id`, `uav_id` (FK), `mission_id` (FK nullable), `source_type` (`SIMULATED_MOCK|PX4_SITL|HARDWARE_LIVE`), `lat`, `lon`, `alt_m`, `ground_speed_ms`, `vertical_speed_ms`, `heading_deg`, `roll_deg`, `pitch_deg`, `yaw_deg`, `battery_pct`, `battery_voltage`, `gps_fix`, `signal_strength_pct`, `flight_mode`, `armed`, `localization_mode`, `timestamp`.
9. `inspections`: `id`, `mission_id` (FK), `asset_id` (FK), `uav_id` (FK), `inspected_at`, `summary`, `overall_condition`, `coverage_pct`.
10. `detection_images`: `id`, `mission_id` (FK nullable), `asset_id` (FK nullable), `uav_id` (FK nullable), `filename`, `storage_path`, `annotated_path`, `image_type` (`RGB|THERMAL`), `width`, `height`, `captured_at`, `metadata_json`.
11. `defects`: `id`, `detection_image_id` (FK), `mission_id` (FK nullable), `asset_id` (FK nullable), `uav_id` (FK nullable), `class_label`, `confidence`, `bbox_json`, `severity`, `review_status`, `provenance` (`MODEL_INFERENCE|DEMO_SYNTHETIC`), `lat`, `lon`, `operator_remarks`, `resolved_at`.
12. `ai_models`: `id`, `name`, `framework`, `task_type`, `description`, `is_active`.
13. `model_versions`: `id`, `model_id` (FK), `version`, `weights_path`, `format` (`pt|onnx|tensorrt`), `class_mapping_json`, `metrics_json` (null unless evaluated on real validation data), `status`, `created_at`.
14. `safety_rules`: `id`, `rule_code`, `name`, `category`, `threshold_value`, `unit`, `is_mandatory`, `description`.
15. `safety_events`: `id`, `rule_id` (FK), `mission_id` (FK nullable), `uav_id` (FK nullable), `validation_result` (`APPROVED|REJECTED|REQUIRES_REPLANNING|EMERGENCY_ACTION`), `reason`, `recommended_action`, `timestamp`.
16. `navigation_events`: `id`, `mission_id` (FK nullable), `uav_id` (FK nullable), `event_type`, `localization_mode`, `confidence`, `original_path_json`, `replanned_path_json`, `obstacle_json`, `timestamp`.
17. `simulation_scenarios`: `id`, `name`, `description`, `corridor_id` (FK), `config_json`, `is_deterministic`.
18. `simulation_runs`: `id`, `scenario_id` (FK), `mission_id` (FK nullable), `adapter_type`, `status`, `current_stage`, `stage_name`, `elapsed_s`, `started_at`, `ended_at`.
19. `maintenance_records`: `id`, `uav_id` (FK nullable), `asset_id` (FK nullable), `record_type`, `description`, `performed_by`, `performed_at`, `status`.
20. `reports`: `id`, `mission_id` (FK), `title`, `format`, `file_path`, `summary_json`, `generated_by` (FK), `created_at`.
21. `audit_logs`: `id`, `user_id` (FK nullable), `action`, `resource_type`, `resource_id`, `details_json`, `created_at`.
