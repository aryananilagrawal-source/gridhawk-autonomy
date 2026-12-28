import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Pause, Play, Plus, ShieldAlert, Square } from 'lucide-react';
import { api } from '../../services/api';
import { CorridorMap } from '../../components/maps/CorridorMap';
import { ErrorState, LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { Asset, Corridor, Mission, UAV } from '../../types';

export function MissionsPage() {
  const qc = useQueryClient();
  const missions = useQuery({ queryKey: ['missions'], queryFn: () => api.get<Mission[]>('/missions') });
  const fleet = useQuery({ queryKey: ['fleet'], queryFn: () => api.get<UAV[]>('/fleet') });
  const corridors = useQuery({ queryKey: ['corridors'], queryFn: () => api.get<Corridor[]>('/corridors') });
  const assets = useQuery({ queryKey: ['assets'], queryFn: () => api.get<Asset[]>('/assets') });

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [feedback, setFeedback] = useState<string>('');

  const [name, setName] = useState('Alpha Sector 10km Re-Inspection');
  const [uavId, setUavId] = useState('');
  const [corridorId, setCorridorId] = useState('');
  const [altM, setAltM] = useState(50);
  const [velMs, setVelMs] = useState(12);
  const [batRes, setBatRes] = useState(20);
  const [clearanceM, setClearanceM] = useState(8);

  const createMut = useMutation({
    mutationFn: () => {
      const targetUav = uavId || fleet.data?.[0]?.id || '';
      const targetCorridor = corridorId || corridors.data?.[0]?.id || '';
      const towerWps = (assets.data || [])
        .filter((a) => a.category === 'TOWER')
        .slice(0, 6)
        .map((a, idx) => ({
          sequence_index: idx,
          lat: a.lat,
          lon: a.lon,
          altitude_m: altM,
          action_type: 'INSPECT_TOWER',
          target_asset_id: a.id,
        }));
      return api.post<Mission>('/missions', {
        name,
        description: 'Configured via Mission Planning Console',
        uav_id: targetUav,
        corridor_id: targetCorridor,
        inspection_altitude_m: altM,
        max_velocity_ms: velMs,
        battery_reserve_pct: batRes,
        obstacle_clearance_m: clearanceM,
        waypoints: towerWps,
      });
    },
    onSuccess: (m) => {
      qc.invalidateQueries({ queryKey: ['missions'] });
      setSelectedId(m.id);
      setShowCreate(false);
      setFeedback(`Mission '${m.name}' created.`);
    },
  });

  const validateMut = useMutation({
    mutationFn: (id: string) => api.post<{ valid: boolean; errors: string[] }>(`/missions/${id}/validate`),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['missions'] });
      setFeedback(res.valid ? 'Pre-flight safety validation PASSED.' : `Validation FAILED: ${res.errors.join('; ')}`);
    },
  });

  const actionMut = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'start' | 'pause' | 'resume' | 'abort' }) =>
      api.post(`/missions/${id}/${action}`),
    onSuccess: (_, vars) => {
      qc.invalidateQueries({ queryKey: ['missions'] });
      setFeedback(`Mission ${vars.action.toUpperCase()} command executed.`);
    },
    onError: (err: Error) => setFeedback(`Command blocked: ${err.message}`),
  });

  if (missions.isLoading) return <LoadingState />;
  if (missions.isError) return <ErrorState message={(missions.error as Error).message} />;

  const activeMission = (missions.data || []).find((m) => m.id === selectedId) || missions.data?.[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Mission Planning & Pre-Flight Validation</h2>
          <p className="text-xs text-aero-muted">Configure waypoints, safety envelopes, and launch deterministic simulations.</p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-accent text-aero-bg text-xs font-semibold hover:bg-aero-accent/90"
        >
          <Plus className="w-4 h-4" /> New Mission
        </button>
      </div>

      {feedback && (
        <div className="px-3.5 py-2 rounded bg-aero-elevated border border-aero-accent/30 text-xs font-mono text-aero-text">
          {feedback}
        </div>
      )}

      {showCreate && (
        <Panel title="Create Inspection Mission">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div>
              <label className="block text-aero-muted font-mono mb-1">Mission Name</label>
              <input value={name} onChange={(e) => setName(e.target.value)} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Assign UAV</label>
              <select value={uavId || fleet.data?.[0]?.id || ''} onChange={(e) => setUavId(e.target.value)} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5">
                {(fleet.data || []).map((u) => (
                  <option key={u.id} value={u.id}>{u.callsign} ({u.status} - {u.battery_pct}%)</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Corridor</label>
              <select value={corridorId || corridors.data?.[0]?.id || ''} onChange={(e) => setCorridorId(e.target.value)} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5">
                {(corridors.data || []).map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Inspection Altitude (m)</label>
              <input type="number" value={altM} onChange={(e) => setAltM(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Max Velocity (m/s)</label>
              <input type="number" value={velMs} onChange={(e) => setVelMs(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Obstacle Clearance (m)</label>
              <input type="number" value={clearanceM} onChange={(e) => setClearanceM(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <button onClick={() => setShowCreate(false)} className="px-3 py-1.5 text-xs text-aero-muted">Cancel</button>
            <button
              onClick={() => createMut.mutate()}
              disabled={createMut.isPending}
              className="px-4 py-1.5 rounded bg-aero-teal text-aero-bg text-xs font-semibold"
            >
              {createMut.isPending ? 'Saving...' : 'Save Mission'}
            </button>
          </div>
        </Panel>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="Missions Queue" className="lg:col-span-1">
          <div className="space-y-2">
            {(missions.data || []).map((m) => (
              <button
                key={m.id}
                onClick={() => setSelectedId(m.id)}
                className={`w-full text-left p-3 rounded border transition-colors ${
                  activeMission?.id === m.id
                    ? 'bg-aero-elevated border-aero-accent/50'
                    : 'bg-aero-surface border-white/5 hover:border-white/15'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold truncate">{m.name}</span>
                  <StatusBadge status={m.status} />
                </div>
                <div className="flex items-center justify-between mt-1.5 text-[11px] font-mono text-aero-muted">
                  <span>Val: {m.validation_status}</span>
                  <span>{m.progress_pct.toFixed(0)}%</span>
                </div>
              </button>
            ))}
          </div>
        </Panel>

        <Panel
          title={activeMission ? activeMission.name : 'Select Mission'}
          subtitle={activeMission ? `Alt: ${activeMission.inspection_altitude_m}m | Clearance: ${activeMission.obstacle_clearance_m}m | RTH Reserve: ${activeMission.battery_reserve_pct}%` : ''}
          className="lg:col-span-2"
          action={
            activeMission && (
              <div className="flex flex-wrap gap-1.5">
                <button
                  onClick={() => validateMut.mutate(activeMission.id)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-aero-elevated border border-white/15 text-[11px] hover:border-aero-accent"
                >
                  <CheckCircle2 className="w-3.5 h-3.5 text-aero-teal" /> Validate
                </button>
                <button
                  onClick={() => actionMut.mutate({ id: activeMission.id, action: 'start' })}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-aero-accent text-aero-bg text-[11px] font-semibold"
                >
                  <Play className="w-3.5 h-3.5" /> Launch Sim
                </button>
                <button
                  onClick={() => actionMut.mutate({ id: activeMission.id, action: 'pause' })}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-aero-elevated text-[11px]"
                >
                  <Pause className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => actionMut.mutate({ id: activeMission.id, action: 'abort' })}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-aero-crit/20 text-aero-crit border border-aero-crit/30 text-[11px]"
                >
                  <Square className="w-3.5 h-3.5" /> Abort
                </button>
              </div>
            )
          }
        >
          {activeMission && (
            <div className="space-y-4">
              {activeMission.validation_errors_json?.length > 0 && (
                <div className="p-3 rounded bg-aero-crit/10 border border-aero-crit/30 text-xs text-aero-crit flex items-start gap-2">
                  <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
                  <div>{activeMission.validation_errors_json.join(' | ')}</div>
                </div>
              )}
              <CorridorMap
                waypoints={activeMission.waypoints.map((w, i) => ({ lat: w.lat, lon: w.lon, label: `WP${i + 1}` }))}
                plannedPath={activeMission.waypoints.map((w) => [w.lat, w.lon])}
                assets={(assets.data || []).map((a) => ({
                  lat: a.lat,
                  lon: a.lon,
                  asset_code: a.asset_code,
                  health_status: a.health_status,
                }))}
                height={320}
              />
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
