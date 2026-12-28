import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { api } from '../../services/api';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { UAV } from '../../types';

export function FleetPage() {
  const qc = useQueryClient();
  const fleet = useQuery({ queryKey: ['fleet'], queryFn: () => api.get<UAV[]>('/fleet') });
  const [showAdd, setShowAdd] = useState(false);
  const [callsign, setCallsign] = useState('AG-SWIFT-05');
  const [name, setName] = useState('Swift-05 Corridor Unit');
  const [model, setModel] = useState('PX4-X500-Inspection');

  const addMut = useMutation({
    mutationFn: () => api.post('/fleet', { callsign, name, model, is_simulated: true }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['fleet'] });
      setShowAdd(false);
    },
  });

  if (fleet.isLoading) return <LoadingState />;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold">UAV Fleet Management</h2>
          <p className="text-xs text-aero-muted">Register and monitor simulated inspection vehicles.</p>
        </div>
        <button
          onClick={() => setShowAdd(!showAdd)}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-accent text-aero-bg text-xs font-semibold"
        >
          <Plus className="w-4 h-4" /> Register UAV
        </button>
      </div>

      {showAdd && (
        <Panel title="Register Simulated UAV">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <input value={callsign} onChange={(e) => setCallsign(e.target.value)} placeholder="Callsign" className="bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" className="bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
            <input value={model} onChange={(e) => setModel(e.target.value)} placeholder="Model" className="bg-aero-bg border border-white/15 rounded px-2.5 py-1.5" />
          </div>
          <div className="mt-3 flex justify-end">
            <button onClick={() => addMut.mutate()} className="px-4 py-1.5 rounded bg-aero-teal text-aero-bg text-xs font-semibold">
              Save UAV
            </button>
          </div>
        </Panel>
      )}

      <Panel title="Registered Vehicles">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="border-b border-white/10 text-aero-muted font-mono text-[10px] uppercase">
                <th className="pb-2">Callsign</th>
                <th className="pb-2">Name</th>
                <th className="pb-2">Model</th>
                <th className="pb-2">Status</th>
                <th className="pb-2">Battery</th>
                <th className="pb-2">Endurance</th>
                <th className="pb-2">Provenance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {(fleet.data || []).map((u) => (
                <tr key={u.id}>
                  <td className="py-2.5 font-mono text-aero-accent">{u.callsign}</td>
                  <td className="py-2.5">{u.name}</td>
                  <td className="py-2.5 text-aero-muted">{u.model}</td>
                  <td className="py-2.5"><StatusBadge status={u.status} /></td>
                  <td className="py-2.5 font-mono">{u.battery_pct.toFixed(0)}%</td>
                  <td className="py-2.5 font-mono">{u.max_flight_duration_min} min</td>
                  <td className="py-2.5 font-mono text-[10px] text-aero-warn">{u.is_simulated ? 'SIMULATED' : 'HARDWARE'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
