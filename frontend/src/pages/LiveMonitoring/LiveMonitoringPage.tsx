import React, { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../../services/api';
import { useWebSocket } from '../../hooks/useWebSocket';
import { CorridorMap } from '../../components/maps/CorridorMap';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';
import type { UAV } from '../../types';

interface TelemetrySample {
  time: string;
  alt_m: number;
  ground_speed_ms: number;
  battery_pct: number;
  lat: number;
  lon: number;
  heading_deg: number;
  localization_mode: string;
  flight_mode: string;
  source_type: string;
}

export function LiveMonitoringPage() {
  const fleet = useQuery({ queryKey: ['fleet'], queryFn: () => api.get<UAV[]>('/fleet') });
  const [selectedUavId, setSelectedUavId] = useState<string | null>(null);
  const activeUav = (fleet.data || []).find((u) => u.id === selectedUavId) || fleet.data?.[0];

  const [samples, setSamples] = useState<TelemetrySample[]>([]);
  const { connected, lastEvent } = useWebSocket<Record<string, unknown>>(
    activeUav ? `/telemetry/${activeUav.id}` : null
  );

  const history = useQuery({
    queryKey: ['telemetry-history', activeUav?.id],
    queryFn: () => api.get<TelemetrySample[]>(`/telemetry/${activeUav!.id}/history?limit=20`),
    enabled: !!activeUav,
  });

  useEffect(() => {
    if (history.data) {
      setSamples(
        [...history.data].reverse().map((r, i) => ({
          ...r,
          time: `T-${history.data!.length - i}`,
        }))
      );
    }
  }, [history.data]);

  useEffect(() => {
    if (lastEvent && lastEvent.event_type === 'TELEMETRY_UPDATE') {
      const p = lastEvent.payload as unknown as TelemetrySample;
      setSamples((prev) => [
        ...prev.slice(-29),
        { ...p, time: new Date(lastEvent.timestamp).toLocaleTimeString() },
      ]);
    }
  }, [lastEvent]);

  if (fleet.isLoading) return <LoadingState />;

  const latest = samples[samples.length - 1];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* Left: UAV List */}
      <Panel title="Fleet Units" className="lg:col-span-3">
        <div className="space-y-2">
          {(fleet.data || []).map((u) => (
            <button
              key={u.id}
              onClick={() => setSelectedUavId(u.id)}
              className={`w-full text-left p-2.5 rounded border ${
                activeUav?.id === u.id ? 'bg-aero-elevated border-aero-accent/50' : 'bg-aero-surface border-white/5'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-aero-accent">{u.callsign}</span>
                <StatusBadge status={u.status} />
              </div>
              <div className="text-[11px] text-aero-muted mt-1">
                {u.is_simulated ? 'SIMULATED UNIT' : 'HARDWARE'} // Bat: {u.battery_pct}%
              </div>
            </button>
          ))}
        </div>
      </Panel>

      {/* Center: Live Map & Charts */}
      <div className="lg:col-span-6 space-y-4">
        <Panel
          title="Live Corridor Position"
          subtitle={`WebSocket: ${connected ? 'CONNECTED' : 'RECONNECTING'} // Source: ${latest?.source_type || 'SIMULATED_MOCK'}`}
        >
          <CorridorMap
            uavPos={latest ? { lat: latest.lat, lon: latest.lon, heading: latest.heading_deg } : activeUav ? { lat: activeUav.current_lat, lon: activeUav.current_lon } : null}
            actualPath={samples.map((s) => [s.lat, s.lon])}
            height={280}
          />
        </Panel>

        <Panel title="Altitude & Speed Telemetry">
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={samples}>
                <XAxis dataKey="time" stroke="#8D9CB1" fontSize={10} />
                <YAxis stroke="#8D9CB1" fontSize={10} />
                <Tooltip contentStyle={{ backgroundColor: '#121E30', borderColor: '#24344d', fontSize: '11px' }} />
                <Line type="monotone" dataKey="alt_m" stroke="#45B8F5" dot={false} strokeWidth={2} name="Alt (m)" />
                <Line type="monotone" dataKey="ground_speed_ms" stroke="#45D6B0" dot={false} strokeWidth={2} name="Speed (m/s)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      {/* Right: Telemetry Readouts */}
      <Panel title="Flight Telemetry" subtitle="Deterministic sensor frame" className="lg:col-span-3">
        <div className="space-y-2.5 text-xs font-mono">
          {[
            ['SOURCE', latest?.source_type || 'SIMULATED_MOCK'],
            ['LATITUDE', (latest?.lat ?? activeUav?.current_lat ?? 0).toFixed(6)],
            ['LONGITUDE', (latest?.lon ?? activeUav?.current_lon ?? 0).toFixed(6)],
            ['ALTITUDE AGL', `${(latest?.alt_m ?? activeUav?.current_alt ?? 0).toFixed(1)} m`],
            ['GROUND SPEED', `${(latest?.ground_speed_ms ?? 0).toFixed(1)} m/s`],
            ['BATTERY', `${(latest?.battery_pct ?? activeUav?.battery_pct ?? 0).toFixed(1)} %`],
            ['FLIGHT MODE', latest?.flight_mode || activeUav?.flight_mode || 'STANDBY'],
            ['LOCALIZATION', latest?.localization_mode || 'GNSS_FIX'],
          ].map(([k, v]) => (
            <div key={k} className="flex justify-between py-1.5 border-b border-white/5">
              <span className="text-aero-muted">{k}</span>
              <span className="text-aero-text">{v}</span>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
