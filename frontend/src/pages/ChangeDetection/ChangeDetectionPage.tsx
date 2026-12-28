import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { api } from '../../services/api';
import { LoadingState, Panel } from '../../components/common/UI';

interface ImageItem {
  id: string;
  filename: string;
  captured_at: string;
  original_url: string;
}

interface CompareResult {
  comparison_note: string;
  similarity_score: number;
  previous_url: string;
  current_url: string;
  difference_overlay_url: string;
  previous_defects_count: number;
  current_defects_count: number;
}

export function ChangeDetectionPage() {
  const list = useQuery({
    queryKey: ['change-images'],
    queryFn: () => api.get<{ images: ImageItem[] }>('/change-detection/comparisons'),
  });

  const [prevId, setPrevId] = useState('');
  const [currId, setCurrId] = useState('');
  const [result, setResult] = useState<CompareResult | null>(null);

  const compareMut = useMutation({
    mutationFn: () => {
      const imgs = list.data?.images || [];
      return api.post<CompareResult>('/change-detection/compare', {
        previous_image_id: prevId || imgs[0]?.id,
        current_image_id: currId || imgs[1]?.id || imgs[0]?.id,
      });
    },
    onSuccess: (res) => setResult(res),
  });

  if (list.isLoading) return <LoadingState />;
  const imgs = list.data?.images || [];

  return (
    <div className="space-y-4">
      <Panel title="Historical Inspection Change Detection" subtitle="Compare captured frames across inspection runs">
        <div className="flex flex-wrap items-end gap-3 text-xs">
          <div className="flex-1 min-w-[200px]">
            <label className="block font-mono text-aero-muted mb-1">Baseline (Previous)</label>
            <select value={prevId || imgs[0]?.id || ''} onChange={(e) => setPrevId(e.target.value)} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-2">
              {imgs.map((i) => (
                <option key={i.id} value={i.id}>{i.filename}</option>
              ))}
            </select>
          </div>
          <div className="flex-1 min-w-[200px]">
            <label className="block font-mono text-aero-muted mb-1">Current Inspection</label>
            <select value={currId || imgs[1]?.id || imgs[0]?.id || ''} onChange={(e) => setCurrId(e.target.value)} className="w-full bg-aero-bg border border-white/15 rounded px-2.5 py-2">
              {imgs.map((i) => (
                <option key={i.id} value={i.id}>{i.filename}</option>
              ))}
            </select>
          </div>
          <button
            onClick={() => compareMut.mutate()}
            disabled={imgs.length === 0 || compareMut.isPending}
            className="px-4 py-2 rounded bg-aero-accent text-aero-bg font-semibold"
          >
            {compareMut.isPending ? 'Computing...' : 'Compute Difference'}
          </button>
        </div>

        {result && (
          <div className="mt-5 space-y-3">
            <div className="p-3 rounded bg-aero-warn/10 border border-aero-warn/30 text-xs font-mono text-aero-warn">
              {result.comparison_note} | Similarity: {(result.similarity_score * 100).toFixed(1)}%
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <div className="text-[10px] font-mono text-aero-muted mb-1">PREVIOUS</div>
                <img src={result.previous_url} alt="Previous" className="w-full rounded border border-white/10" />
              </div>
              <div>
                <div className="text-[10px] font-mono text-aero-muted mb-1">CURRENT</div>
                <img src={result.current_url} alt="Current" className="w-full rounded border border-white/10" />
              </div>
              <div>
                <div className="text-[10px] font-mono text-aero-muted mb-1">DIFFERENCE HEATMAP</div>
                <img src={result.difference_overlay_url} alt="Difference" className="w-full rounded border border-white/10" />
              </div>
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}
