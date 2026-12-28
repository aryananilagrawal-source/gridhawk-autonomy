import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '../../services/api';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { SafetyEvent, SafetyRule } from '../../types';

export function SafetyPage() {
  const qc = useQueryClient();
  const rules = useQuery({ queryKey: ['safety-rules'], queryFn: () => api.get<SafetyRule[]>('/safety/rules') });
  const events = useQuery({ queryKey: ['safety-events'], queryFn: () => api.get<SafetyEvent[]>('/safety/events') });

  const [alt, setAlt] = useState(50);
  const [bat, setBat] = useState(80);
  const [obsDist, setObsDist] = useState(12);
  const [testResult, setTestResult] = useState<{ validation_result: string; reason: string; recommended_action: string } | null>(null);

  const validateMut = useMutation({
    mutationFn: () =>
      api.post<{ validation_result: string; reason: string; recommended_action: string }>('/safety/validate', {
        proposed_altitude_m: alt,
        battery_pct: bat,
        obstacle_distance_m: obsDist,
        localization_confidence: 0.95,
        comms_latency_ms: 40,
        within_geofence: true,
      }),
    onSuccess: (res) => {
      setTestResult(res);
      qc.invalidateQueries({ queryKey: ['safety-events'] });
    },
  });

  if (rules.isLoading) return <LoadingState />;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Deterministic Safety Rules" subtitle="Mandatory guardrails — cannot be bypassed by AI">
          <div className="space-y-2">
            {(rules.data || []).map((r) => (
              <div key={r.id} className="p-3 rounded bg-aero-surface border border-white/10 flex items-center justify-between gap-3">
                <div>
                  <div className="text-xs font-semibold text-aero-text">{r.name}</div>
                  <div className="text-[11px] text-aero-muted">{r.description}</div>
                </div>
                <div className="text-right font-mono shrink-0">
                  <div className="text-sm text-aero-accent">{r.threshold_value} {r.unit}</div>
                  <div className="text-[10px] text-aero-teal">{r.category}</div>
                </div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Safety Engine Verification Sandbox" subtitle="Test proposed autonomous action against deterministic rules">
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div>
              <label className="block text-aero-muted font-mono mb-1">Altitude (m)</label>
              <input type="number" value={alt} onChange={(e) => setAlt(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Battery (%)</label>
              <input type="number" value={bat} onChange={(e) => setBat(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
            <div>
              <label className="block text-aero-muted font-mono mb-1">Obstacle (m)</label>
              <input type="number" value={obsDist} onChange={(e) => setObsDist(Number(e.target.value))} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            </div>
          </div>
          <button
            onClick={() => validateMut.mutate()}
            className="mt-3 px-4 py-2 rounded bg-aero-accent text-aero-bg text-xs font-semibold"
          >
            Run Safety Validation
          </button>

          {testResult && (
            <div className="mt-4 p-3 rounded bg-aero-surface border border-white/10 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-aero-muted">RESULT</span>
                <StatusBadge status={testResult.validation_result} />
              </div>
              <div>{testResult.reason}</div>
              <div className="text-aero-accent font-mono text-[11px]">Action: {testResult.recommended_action}</div>
            </div>
          )}
        </Panel>
      </div>

      <Panel title="Safety Validation Audit Log">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-white/10 text-aero-muted font-mono text-[10px] uppercase">
                <th className="pb-2">Result</th>
                <th className="pb-2">Reason</th>
                <th className="pb-2">Recommended Action</th>
                <th className="pb-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {(events.data || []).map((e) => (
                <tr key={e.id}>
                  <td className="py-2"><StatusBadge status={e.validation_result} /></td>
                  <td className="py-2">{e.reason}</td>
                  <td className="py-2 text-aero-muted">{e.recommended_action}</td>
                  <td className="py-2 font-mono text-[11px] text-aero-muted">{new Date(e.timestamp).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
