export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'ADMIN' | 'OPERATOR' | 'ANALYST' | 'VIEWER';
  is_active: boolean;
}

export interface UAV {
  id: string;
  callsign: string;
  name: string;
  model: string;
  uav_type: string;
  battery_capacity_mah: number;
  max_flight_duration_min: number;
  status: string;
  battery_pct: number;
  current_lat: number;
  current_lon: number;
  current_alt: number;
  ground_speed_ms: number;
  flight_mode: string;
  is_simulated: boolean;
  last_heartbeat: string;
  last_maintenance_at: string | null;
}

export interface Corridor {
  id: string;
  name: string;
  description: string;
  length_km: number;
  start_lat: number;
  start_lon: number;
  end_lat: number;
  end_lon: number;
}

export interface Waypoint {
  id?: string;
  sequence_index: number;
  lat: number;
  lon: number;
  altitude_m: number;
  action_type: string;
  target_asset_id?: string | null;
}

export interface Mission {
  id: string;
  name: string;
  description: string;
  uav_id: string;
  corridor_id: string;
  status: string;
  priority: string;
  inspection_altitude_m: number;
  max_velocity_ms: number;
  battery_reserve_pct: number;
  obstacle_clearance_m: number;
  camera_config: string;
  rth_lat: number;
  rth_lon: number;
  validation_status: string;
  validation_errors_json: string[];
  progress_pct: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  waypoints: Waypoint[];
}

export interface Asset {
  id: string;
  corridor_id: string;
  asset_code: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
  elevation_m: number;
  health_status: string;
  health_score: number;
  maintenance_priority: string;
  last_inspection_at: string | null;
  metadata_json: Record<string, unknown>;
}

export interface Defect {
  id: string;
  detection_image_id: string | null;
  mission_id: string | null;
  asset_id: string | null;
  uav_id: string | null;
  class_label: string;
  confidence: number;
  bbox_json: number[];
  severity: 'MINOR' | 'MAJOR' | 'CRITICAL';
  review_status: 'PENDING' | 'CONFIRMED' | 'REJECTED' | 'RESOLVED';
  provenance: string;
  lat: number | null;
  lon: number | null;
  operator_remarks: string;
  detected_at: string;
  original_url?: string | null;
  annotated_url?: string | null;
  image_type?: string;
}

export interface SafetyRule {
  id: string;
  rule_code: string;
  name: string;
  category: string;
  threshold_value: number;
  unit: string;
  is_mandatory: boolean;
  description: string;
}

export interface SafetyEvent {
  id: string;
  mission_id: string | null;
  uav_id: string | null;
  validation_result: string;
  reason: string;
  recommended_action: string;
  timestamp: string;
}
