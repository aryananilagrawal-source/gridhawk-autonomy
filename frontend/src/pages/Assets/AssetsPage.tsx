import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { Asset, Defect } from '../../types';

export function AssetsPage() {
  const [category, setCategory] = useState('');
  const [health, setHealth] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const assets = useQuery({
    queryKey: ['assets', category, health],
    queryFn: () => {
      const params = new URLSearchParams();
      if (category) params.set('category', category);
      if (health) params.set('health_status', health);
      return api.get<Asset[]>(`/assets?${params.toString()}`);
    },
  });

  const activeId = selectedId || assets.data?.[0]?.id;
  const history = useQuery({
    queryKey: ['asset-history', activeId],
    queryFn: () => api.get<{ asset: Asset; defects: Defect[]; inspections: { id: string; inspected_at: string; summary: string }[] }>(`/assets/${activeId}/history`),
    enabled: !!activeId,
  });

  if (assets.isLoading) return <LoadingState />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Infrastructure Asset Registry</h2>
          <p className="text-xs text-aero-muted">Towers, conductors, insulators, and substations across Transmission Corridor Alpha.</p>
        </div>
        <div className="flex gap-2 text-xs">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="bg-aero-panel border border-white/15 rounded px-2.5 py-1.5">
            <option value="">All Categories</option>
            <option value="TOWER">TOWER</option>
            <option value="CONDUCTOR">CONDUCTOR</option>
            <option value="SUBSTATION">SUBSTATION</option>
          </select>
          <select value={health} onChange={(e) => setHealth(e.target.value)} className="bg-aero-panel border border-white/15 rounded px-2.5 py-1.5">
            <option value="">All Health States</option>
            <option value="HEALTHY">HEALTHY</option>
            <option value="MINOR_DEFECT">MINOR_DEFECT</option>
            <option value="MAJOR_DEFECT">MAJOR_DEFECT</option>
            <option value="CRITICAL">CRITICAL</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Corridor Assets" className="lg:col-span-7">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-white/10 text-aero-muted font-mono text-[10px] uppercase">
                  <th className="pb-2">Code</th>
                  <th className="pb-2">Name</th>
                  <th className="pb-2">Category</th>
                  <th className="pb-2">Health</th>
                  <th className="pb-2">Score</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {(assets.data || []).map((a) => (
                  <tr
                    key={a.id}
                    onClick={() => setSelectedId(a.id)}
                    className={`cursor-pointer hover:bg-white/5 ${activeId === a.id ? 'bg-aero-elevated/60' : ''}`}
                  >
                    <td className="py-2 font-mono text-aero-accent">{a.asset_code}</td>
                    <td className="py-2">{a.name}</td>
                    <td className="py-2 font-mono text-aero-muted">{a.category}</td>
                    <td className="py-2"><StatusBadge status={a.health_status} /></td>
                    <td className="py-2 font-mono">{a.health_score.toFixed(0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel title={history.data ? `${history.data.asset.asset_code} — History` : 'Asset Details'} className="lg:col-span-5">
          {history.data && (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-2 font-mono bg-aero-surface p-3 rounded border border-white/5">
                <div><span className="text-aero-muted">COORDS:</span> {history.data.asset.lat}, {history.data.asset.lon}</div>
                <div><span className="text-aero-muted">PRIORITY:</span> {history.data.asset.maintenance_priority}</div>
              </div>
              <div>
                <div className="font-mono text-[10px] text-aero-muted uppercase mb-2">Associated Defects ({history.data.defects.length})</div>
                {history.data.defects.length === 0 ? (
                  <div className="text-aero-muted">No defects recorded.</div>
                ) : (
                  <div className="space-y-2">
                    {history.data.defects.map((d) => (
                      <div key={d.id} className="p-2.5 rounded bg-aero-surface border border-white/10">
                        <div className="flex justify-between">
                          <span className="font-mono font-semibold">{d.class_label}</span>
                          <StatusBadge status={d.severity} />
                        </div>
                        <div className="text-aero-muted mt-1">{d.operator_remarks}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
