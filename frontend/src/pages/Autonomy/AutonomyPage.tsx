import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { CorridorMap } from '../../components/maps/CorridorMap';
import { Panel, StatusBadge } from '../../components/common/UI';

export function AutonomyPage() {
  const qc = useQueryClient();
  const state = useQuery({
    queryKey: ['autonomy-state'],
    queryFn: () => api.get<{ localization_mode: string; confidence: number; position_uncertainty_m: number; available_modes: string[]; vio_slam_note: string }>('/autonomy/state'),
  });
  const [planner, setPlanner] = useState<'ASTAR' | 'RRT_STAR'>('ASTAR');
  const [plannedPath, setPlannedPath] = useState<[number, number][]>([[37.4219, -122.084], [37.5019, -122.034]]);
  const [obstacles] = useState([{ type: 'Simulated Tower Crane', lat: 37.4615, lon: -122.0591, radius_m: 15 }]);
  const [safetyNote, setSafetyNote] = useState('');

  const locMut = useMutation({
    mutationFn: (mode: string) => api.post('/autonomy/localization-mode', { mode }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['autonomy-state'] }),
  });

  const planMut = useMutation({
    mutationFn: () =>
      api.post<{ path: [number, number][]; safety: { validation_result: string; reason: string } }>('/autonomy/plan', {
        planner,
        start: [37.4219, -122.084],
        goal: [37.5019, -122.034],
        obstacles,
        clearance_m: 10,
      }),
    onSuccess: (res) => {
      setPlannedPath(res.path);
      setSafetyNote(`${res.safety.validation_result}: ${res.safety.reason}`);
    },
  });

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="GPS-Denied Localization Interface" subtitle="VIO / SLAM fallback state">
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-aero-muted font-mono">ACTIVE SOURCE</span>
              <StatusBadge status={state.data?.localization_mode || 'GNSS_FIX'} />
            </div>
            <div className="flex items-center justify-between font-mono">
              <span className="text-aero-muted">CONFIDENCE</span>
              <span>{((state.data?.confidence ?? 0.98) * 100).toFixed(0)}%</span>
            </div>
            <div className="flex items-center justify-between font-mono">
              <span className="text-aero-muted">UNCERTAINTY</span>
              <span>±{state.data?.position_uncertainty_m ?? 0.35} m</span>
            </div>
            <div className="pt-2 border-t border-white/10">
              <div className="text-[10px] font-mono text-aero-muted mb-2">SIMULATE LOCALIZATION MODE</div>
              <div className="grid grid-cols-2 gap-1.5">
                {(state.data?.available_modes || []).map((m) => (
                  <button
                    key={m}
                    onClick={() => locMut.mutate(m)}
                    className={`px-2 py-1.5 rounded text-[10px] font-mono border ${
                      state.data?.localization_mode === m
                        ? 'bg-aero-accent/20 border-aero-accent text-aero-accent'
                        : 'bg-aero-surface border-white/10 text-aero-muted hover:text-aero-text'
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>
            <p className="text-[10px] text-aero-muted italic">{state.data?.vio_slam_note}</p>
          </div>
        </Panel>

        <Panel
          title="Hybrid Path Planning & Obstacle Avoidance"
          subtitle="A* occupancy grid & RRT* local replanning gated by Safety Engine"
          className="lg:col-span-2"
          action={
            <div className="flex items-center gap-2">
              <select
                value={planner}
                onChange={(e) => setPlanner(e.target.value as 'ASTAR' | 'RRT_STAR')}
                className="bg-aero-bg border border-white/15 rounded px-2 py-1 text-xs font-mono"
              >
                <option value="ASTAR">A* Grid Planner</option>
                <option value="RRT_STAR">RRT* Detour</option>
              </select>
              <button
                onClick={() => planMut.mutate()}
                className="px-3 py-1 rounded bg-aero-accent text-aero-bg text-xs font-semibold"
              >
                Compute & Validate Route
              </button>
            </div>
          }
        >
          {safetyNote && (
            <div className="mb-3 px-3 py-2 rounded bg-aero-teal/10 border border-aero-teal/30 text-xs font-mono text-aero-teal">
              {safetyNote}
            </div>
          )}
          <CorridorMap plannedPath={plannedPath} obstacles={obstacles} height={320} />
        </Panel>
      </div>
    </div>
  );
}
