import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileText } from 'lucide-react';
import { api } from '../../services/api';
import { LoadingState, Panel } from '../../components/common/UI';
import type { Mission } from '../../types';

interface ReportItem {
  id: string;
  mission_id: string;
  title: string;
  format: string;
  created_at: string;
  summary_json: { total_defects?: number; critical?: number; uav_callsign?: string };
}

export function ReportsPage() {
  const qc = useQueryClient();
  const reports = useQuery({ queryKey: ['reports'], queryFn: () => api.get<ReportItem[]>('/reports') });
  const missions = useQuery({ queryKey: ['missions'], queryFn: () => api.get<Mission[]>('/missions') });

  const [missionId, setMissionId] = useState('');
  const [format, setFormat] = useState<'PDF' | 'CSV'>('PDF');

  const genMut = useMutation({
    mutationFn: () =>
      api.post<ReportItem>('/reports/generate', {
        mission_id: missionId || missions.data?.[0]?.id,
        format,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['reports'] }),
  });

  if (reports.isLoading) return <LoadingState />;

  return (
    <div className="space-y-4">
      <Panel title="Generate Automated Inspection Report" subtitle="Compiled from persisted mission, defect, and asset records">
        <div className="flex flex-wrap items-end gap-3 text-xs">
          <div className="flex-1 min-w-[220px]">
            <label className="block font-mono text-aero-muted mb-1">Select Mission</label>
            <select
              value={missionId || missions.data?.[0]?.id || ''}
              onChange={(e) => setMissionId(e.target.value)}
              className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-2"
            >
              {(missions.data || []).map((m) => (
                <option key={m.id} value={m.id}>{m.name} ({m.status})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-mono text-aero-muted mb-1">Format</label>
            <select
              value={format}
              onChange={(e) => setFormat(e.target.value as 'PDF' | 'CSV')}
              className="bg-aero-bg border border-white/15 rounded px-3 py-2"
            >
              <option value="PDF">PDF Engineering Report</option>
              <option value="CSV">CSV Defect Export</option>
            </select>
          </div>
          <button
            onClick={() => genMut.mutate()}
            disabled={genMut.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-aero-accent text-aero-bg font-semibold"
          >
            <FileText className="w-4 h-4" />
            {genMut.isPending ? 'Generating...' : 'Generate Report'}
          </button>
        </div>
      </Panel>

      <Panel title="Generated Reports">
        <div className="space-y-2">
          {(reports.data || []).length === 0 ? (
            <div className="text-xs text-aero-muted">No reports generated yet. Select a mission above to generate one.</div>
          ) : (
            (reports.data || []).map((r) => (
              <div key={r.id} className="p-3 rounded bg-aero-surface border border-white/10 flex items-center justify-between gap-4 text-xs">
                <div>
                  <div className="font-semibold text-aero-text">{r.title}</div>
                  <div className="font-mono text-[11px] text-aero-muted mt-0.5">
                    {r.format} | Defects: {r.summary_json?.total_defects ?? 0} (Critical: {r.summary_json?.critical ?? 0}) | {new Date(r.created_at).toLocaleString()}
                  </div>
                </div>
                <a
                  href={`/api/v1/reports/${r.id}/download`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-aero-elevated border border-white/15 hover:border-aero-accent text-aero-accent font-mono"
                >
                  <Download className="w-3.5 h-3.5" /> Download
                </a>
              </div>
            ))
          )}
        </div>
      </Panel>
    </div>
  );
}
