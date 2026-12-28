import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Upload, Flame } from 'lucide-react';
import { api } from '../../services/api';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { Defect } from '../../types';

export function DetectionPage() {
  const qc = useQueryClient();
  const defects = useQuery({ queryKey: ['defects'], queryFn: () => api.get<Defect[]>('/detection/results') });
  const models = useQuery({ queryKey: ['ai-models'], queryFn: () => api.get<{ models: { id: string; name: string; framework: string; description: string; versions: { version: string; format: string; status: string; metrics_json: Record<string, unknown> | null }[] }[] }>('/detection/models') });

  const [confidence, setConfidence] = useState(0.45);
  const [selected, setSelected] = useState<Defect | null>(null);
  const [uploadStatus, setUploadStatus] = useState('');
  const [agentRes, setAgentRes] = useState<{
    agent_recommendation: string;
    agent_confidence: number;
    provenance: string;
    safety_gate_result: string;
    final_authorized_action: string;
  } | null>(null);

  const agentMut = useMutation({
    mutationFn: (d: Defect) =>
      api.post<{
        agent_recommendation: string;
        agent_confidence: number;
        provenance: string;
        safety_gate_result: string;
        final_authorized_action: string;
      }>('/detection/ai-agent/analyze', {
        defect_severity: d.severity,
        detection_confidence: d.confidence,
        battery_pct: 78,
        obstacle_distance_m: 15,
        localization_confidence: 0.94,
      }),
    onSuccess: (res) => setAgentRes(res),
  });

  const uploadMut = useMutation({
    mutationFn: async ({ file, thermal }: { file: File; thermal: boolean }) => {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('confidence', String(confidence));
      return api.post<{ provenance: string; inference_latency_ms: number; defects: Defect[] }>(
        thermal ? '/detection/thermal' : '/detection/images',
        fd
      );
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ['defects'] });
      if (res.defects[0]) setSelected(res.defects[0]);
      setUploadStatus(`Processed (${res.provenance}) in ${res.inference_latency_ms}ms — ${res.defects.length} detections.`);
    },
    onError: (e: Error) => setUploadStatus(`Error: ${e.message}`),
  });

  const reviewMut = useMutation({
    mutationFn: ({ id, review_status }: { id: string; review_status: string }) =>
      api.put<Defect>(`/detection/${id}/review`, { review_status }),
    onSuccess: (updated) => {
      qc.invalidateQueries({ queryKey: ['defects'] });
      setSelected(updated);
    },
  });

  if (defects.isLoading) return <LoadingState />;
  const current = selected || defects.data?.[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">AI Infrastructure Defect Detection</h2>
          <p className="text-xs text-aero-muted">Upload RGB or Thermal frames, inspect bounding boxes, and verify operator review.</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-xs font-mono bg-aero-panel border border-white/10 px-3 py-1.5 rounded">
            <span className="text-aero-muted">Conf:</span>
            <input
              type="range"
              min={0.1}
              max={0.95}
              step={0.05}
              value={confidence}
              onChange={(e) => setConfidence(Number(e.target.value))}
            />
            <span>{confidence.toFixed(2)}</span>
          </div>
          <label className="cursor-pointer inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-accent text-aero-bg text-xs font-semibold">
            <Upload className="w-3.5 h-3.5" /> RGB Image
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && uploadMut.mutate({ file: e.target.files[0], thermal: false })}
            />
          </label>
          <label className="cursor-pointer inline-flex items-center gap-1.5 px-3 py-2 rounded bg-aero-warn/20 text-aero-warn border border-aero-warn/40 text-xs font-semibold">
            <Flame className="w-3.5 h-3.5" /> Thermal
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && uploadMut.mutate({ file: e.target.files[0], thermal: true })}
            />
          </label>
        </div>
      </div>

      {uploadStatus && (
        <div className="px-3 py-2 rounded bg-aero-elevated border border-aero-accent/30 text-xs font-mono">
          {uploadStatus}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel title="Detection Queue" className="lg:col-span-4">
          <div className="space-y-2 max-h-[440px] overflow-y-auto pr-1">
            {(defects.data || []).map((d) => (
              <button
                key={d.id}
                onClick={() => setSelected(d)}
                className={`w-full text-left p-2.5 rounded border ${
                  current?.id === d.id ? 'bg-aero-elevated border-aero-accent/50' : 'bg-aero-surface border-white/5'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-mono font-semibold text-aero-text">{d.class_label}</span>
                  <StatusBadge status={d.severity} />
                </div>
                <div className="flex items-center justify-between mt-1 text-[11px] font-mono text-aero-muted">
                  <span>Conf: {(d.confidence * 100).toFixed(0)}% // {d.provenance}</span>
                  <StatusBadge status={d.review_status} />
                </div>
              </button>
            ))}
          </div>
        </Panel>

        <Panel
          title={current ? `Inspection Workspace — ${current.class_label}` : 'No Detection Selected'}
          subtitle={current ? `Provenance: ${current.provenance} | Type: ${current.image_type || 'RGB'}` : ''}
          className="lg:col-span-8"
          action={
            current && (
              <div className="flex gap-1.5">
                <button
                  onClick={() => reviewMut.mutate({ id: current.id, review_status: 'CONFIRMED' })}
                  className="px-2.5 py-1 rounded bg-aero-teal/20 text-aero-teal border border-aero-teal/40 text-[11px] font-mono"
                >
                  Confirm
                </button>
                <button
                  onClick={() => reviewMut.mutate({ id: current.id, review_status: 'REJECTED' })}
                  className="px-2.5 py-1 rounded bg-aero-crit/20 text-aero-crit border border-aero-crit/40 text-[11px] font-mono"
                >
                  Reject
                </button>
                <button
                  onClick={() => reviewMut.mutate({ id: current.id, review_status: 'RESOLVED' })}
                  className="px-2.5 py-1 rounded bg-aero-accent/20 text-aero-accent border border-aero-accent/40 text-[11px] font-mono"
                >
                  Resolve
                </button>
              </div>
            )
          }
        >
          {current && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <div className="text-[10px] font-mono text-aero-muted mb-1">ORIGINAL CAPTURE</div>
                  {current.original_url ? (
                    <img src={current.original_url} alt="Original" className="w-full rounded border border-white/10" />
                  ) : (
                    <div className="h-44 bg-aero-bg rounded border border-white/10 flex items-center justify-center text-xs text-aero-muted">No image</div>
                  )}
                </div>
                <div>
                  <div className="text-[10px] font-mono text-aero-muted mb-1">ANNOTATED INFERENCE</div>
                  {current.annotated_url ? (
                    <img src={current.annotated_url} alt="Annotated" className="w-full rounded border border-white/10" />
                  ) : (
                    <div className="h-44 bg-aero-bg rounded border border-white/10 flex items-center justify-center text-xs text-aero-muted">No overlay</div>
                  )}
                </div>
              </div>
              <div className="p-3 rounded bg-aero-surface border border-white/5 text-xs font-mono space-y-1">
                <div>Remarks: <span className="text-aero-muted">{current.operator_remarks}</span></div>
                <div>BBox: <span className="text-aero-accent">{JSON.stringify(current.bbox_json)}</span></div>
              </div>

              <div className="p-3 rounded bg-aero-elevated/60 border border-aero-accent/30 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[11px] uppercase text-aero-accent">Trained AI Inspection Agent (Safety-Gated)</span>
                  <button
                    onClick={() => agentMut.mutate(current)}
                    disabled={agentMut.isPending}
                    className="px-3 py-1 rounded bg-aero-accent text-aero-bg font-semibold text-[11px]"
                  >
                    {agentMut.isPending ? 'Reasoning...' : 'Run AI Agent Analysis'}
                  </button>
                </div>
                {agentRes && (
                  <div className="font-mono text-[11px] space-y-1 pt-1 border-t border-white/10">
                    <div>Recommendation: <span className="text-aero-teal">{agentRes.agent_recommendation}</span> ({(agentRes.agent_confidence * 100).toFixed(1)}%)</div>
                    <div>Model: <span className="text-aero-muted">{agentRes.provenance}</span></div>
                    <div>Safety Gate: <span className="text-aero-accent">{agentRes.safety_gate_result}</span> → {agentRes.final_authorized_action}</div>
                  </div>
                )}
              </div>
            </div>
          )}
        </Panel>
      </div>

      {/* Model Registry */}
      <Panel title="Registered AI Models" subtitle="Honest evaluation metrics (null until evaluated on labeled validation set)">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(models.data?.models || []).map((m) => (
            <div key={m.id} className="p-3 rounded bg-aero-surface border border-white/10 text-xs">
              <div className="flex justify-between">
                <span className="font-semibold text-aero-accent">{m.name}</span>
                <span className="font-mono text-[10px] text-aero-muted">{m.framework}</span>
              </div>
              <p className="text-aero-muted text-[11px] mt-1">{m.description}</p>
              {m.versions.map((v) => (
                <div key={v.version} className="mt-2 pt-2 border-t border-white/5 font-mono text-[10px] flex justify-between">
                  <span>{v.version} ({v.format})</span>
                  <span className="text-aero-warn">{v.status}</span>
                </div>
              ))}
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
