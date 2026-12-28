import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { AlertTriangle, BatteryWarning, Pause, Play, RotateCcw, WifiOff } from 'lucide-react';
import { api } from '../../services/api';
import { useWebSocket } from '../../hooks/useWebSocket';
import { CorridorMap } from '../../components/maps/CorridorMap';
import { Panel, StatusBadge } from '../../components/common/UI';

interface SimState {
  adapter_type: string;
  is_real_hardware: boolean;
  status: string;
  current_stage: number;
  total_stages: number;
  stage_name: string;
  elapsed_s: number;
  telemetry: {
    lat: number;
    lon: number;
    alt_m: number;
    battery_pct: number;
    ground_speed_ms: number;
    heading_deg: number;
    localization_mode: string;
    flight_mode: string;
  };
  obstacles: { lat: number; lon: number; type: string; radius_m: number }[];
  planned_path: [number, number][];
  actual_path: [number, number][];
  events_log: { timestamp: string; event_type: string; severity: string; message: string }[];
}

export function SimulationPage() {
  const statusQuery = useQuery({
    queryKey: ['sim-status'],
    queryFn: () => api.get<{ active_adapter: SimState; px4_sitl: { connected: boolean; message: string } }>('/simulation/status'),
    refetchInterval: 2000,
  });

  const [liveSim, setLiveSim] = useState<SimState | null>(null);
  const { lastEvent } = useWebSocket<SimState>('/simulation/default');

  useEffect(() => {
    if (lastEvent?.event_type === 'SIMULATION_STATE') {
      setLiveSim(lastEvent.payload);
    }
  }, [lastEvent]);

  const sim = liveSim || statusQuery.data?.active_adapter;

  const ctrlMut = useMutation({
    mutationFn: (action: 'start' | 'pause' | 'resume' | 'reset') => api.post<SimState>(`/simulation/${action}`),
    onSuccess: (s) => setLiveSim(s),
  });

  const eventMut = useMutation({
    mutationFn: (event_type: string) => api.post<SimState>('/simulation/events', { event_type }),
    onSuccess: (s) => setLiveSim(s),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">10 KM Autonomous Simulation Lab</h2>
          <p className="text-xs text-aero-muted">
            Deterministic 15-stage corridor inspection scenario // Adapter: {sim?.adapter_type || 'SIMULATED_MOCK'} (Not real hardware)
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => ctrlMut.mutate('start')} className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-accent text-aero-bg text-xs font-semibold">
            <Play className="w-3.5 h-3.5" /> Start 10km Demo
          </button>
          <button onClick={() => ctrlMut.mutate('pause')} className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-panel border border-white/15 text-xs">
            <Pause className="w-3.5 h-3.5" /> Pause
          </button>
          <button onClick={() => ctrlMut.mutate('resume')} className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-panel border border-white/15 text-xs">
            <Play className="w-3.5 h-3.5" /> Resume
          </button>
          <button onClick={() => ctrlMut.mutate('reset')} className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-panel border border-white/15 text-xs">
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
        </div>
      </div>

      {/* Stage Banner */}
      <Panel>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-[10px] font-mono text-aero-muted uppercase">CURRENT SIMULATION STAGE ({sim?.current_stage ?? 0} / {sim?.total_stages ?? 15})</div>
            <div className="text-sm font-semibold text-aero-accent mt-0.5">{sim?.stage_name || 'Idle'}</div>
          </div>
          <div className="flex items-center gap-4 font-mono text-xs">
            <div>STATE: <StatusBadge status={sim?.status || 'IDLE'} /></div>
            <div>LOC: <StatusBadge status={sim?.telemetry?.localization_mode || 'GNSS_FIX'} /></div>
            <div>BAT: <span className="text-aero-teal">{sim?.telemetry?.battery_pct ?? 98}%</span></div>
            <div>ALT: <span>{sim?.telemetry?.alt_m ?? 0}m</span></div>
          </div>
        </div>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Simulation Corridor Viewport" className="lg:col-span-8">
          <CorridorMap
            uavPos={sim?.telemetry ? { lat: sim.telemetry.lat, lon: sim.telemetry.lon, heading: sim.telemetry.heading_deg } : null}
            plannedPath={sim?.planned_path || []}
            actualPath={sim?.actual_path || []}
            obstacles={sim?.obstacles || []}
            height={340}
          />
        </Panel>

        <div className="lg:col-span-4 space-y-4">
          <Panel title="Fault & Event Injection">
            <div className="grid grid-cols-2 gap-2 text-xs">
              <button onClick={() => eventMut.mutate('OBSTACLE')} className="p-2 rounded bg-aero-surface border border-white/10 hover:border-aero-warn text-left flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-aero-warn" /> Obstacle
              </button>
              <button onClick={() => eventMut.mutate('GNSS_DEGRADATION')} className="p-2 rounded bg-aero-surface border border-white/10 hover:border-aero-warn text-left">
                GNSS Loss (VIO)
              </button>
              <button onClick={() => eventMut.mutate('COMMS_LOSS')} className="p-2 rounded bg-aero-surface border border-white/10 hover:border-aero-crit text-left flex items-center gap-1.5">
                <WifiOff className="w-3.5 h-3.5 text-aero-crit" /> Comms Loss
              </button>
              <button onClick={() => eventMut.mutate('LOW_BATTERY')} className="p-2 rounded bg-aero-surface border border-white/10 hover:border-aero-crit text-left flex items-center gap-1.5">
                <BatteryWarning className="w-3.5 h-3.5 text-aero-crit" /> Low Battery
              </button>
              <button onClick={() => eventMut.mutate('DEFECT')} className="col-span-2 p-2 rounded bg-aero-accent/15 border border-aero-accent/30 text-aero-accent font-semibold text-center">
                Trigger Synthetic Defect
              </button>
            </div>
          </Panel>

          <Panel title="Simulation Event Stream">
            <div className="space-y-1.5 max-h-48 overflow-y-auto text-[11px] font-mono">
              {(sim?.events_log || []).slice().reverse().map((e, i) => (
                <div key={i} className="p-2 rounded bg-aero-surface border border-white/5">
                  <span className="text-aero-accent">[{e.event_type}]</span> {e.message}
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>

      <Panel title="PX4 SITL / Gazebo Harmonic Bridge Status">
        <div className="text-xs font-mono text-aero-muted">
          {statusQuery.data?.px4_sitl?.message}
        </div>
      </Panel>
    </div>
  );
}
