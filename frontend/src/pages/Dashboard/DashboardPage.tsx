import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { api } from '../../services/api';
import { ErrorState, LoadingState, MetricCard, Panel, StatusBadge } from '../../components/common/UI';
import type { Mission, UAV } from '../../types';

interface OverviewData {
  fleet: { total: number; active: number; standby: number; maintenance: number };
  missions: { total: number; completed: number; active: number; scheduled: number; failed_aborted: number };
  assets: { total: number; critical: number; healthy: number };
  defects: { total: number; critical_unresolved: number };
}

interface AnalyticsData {
  defects_by_category: { category: string; count: number }[];
  defects_by_severity: { severity: string; count: number }[];
  inspection_coverage_pct: number;
}

interface RecentEvent {
  id: string;
  source: string;
  severity: string;
  title: string;
  message: string;
  timestamp: string;
}

export function DashboardPage() {
  const overview = useQuery({ queryKey: ['dashboard-overview'], queryFn: () => api.get<OverviewData>('/dashboard/overview') });
  const analytics = useQuery({ queryKey: ['dashboard-analytics'], queryFn: () => api.get<AnalyticsData>('/dashboard/analytics') });
  const events = useQuery({ queryKey: ['dashboard-events'], queryFn: () => api.get<RecentEvent[]>('/dashboard/recent-events') });
  const fleet = useQuery({ queryKey: ['fleet'], queryFn: () => api.get<UAV[]>('/fleet') });
  const missions = useQuery({ queryKey: ['missions'], queryFn: () => api.get<Mission[]>('/missions') });

  if (overview.isLoading) return <LoadingState />;
  if (overview.isError) return <ErrorState message={(overview.error as Error).message} />;

  const ov = overview.data!;

  return (
    <div className="space-y-6">
      {/* Top KPI Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-3">
        <MetricCard label="Total Fleet" value={ov.fleet.total} sub={`${ov.fleet.active} active / ${ov.fleet.standby} standby`} tone="accent" />
        <MetricCard label="Maintenance" value={ov.fleet.maintenance} sub="UAVs locked" tone={ov.fleet.maintenance > 0 ? 'warn' : 'default'} />
        <MetricCard label="Missions" value={ov.missions.total} sub={`${ov.missions.completed} completed / ${ov.missions.active} live`} tone="teal" />
        <MetricCard label="Assets Monitored" value={ov.assets.total} sub={`${ov.assets.critical} critical`} />
        <MetricCard label="Detected Defects" value={ov.defects.total} sub="DB persisted records" tone="warn" />
        <MetricCard label="Critical Unresolved" value={ov.defects.critical_unresolved} sub="Immediate review" tone={ov.defects.critical_unresolved > 0 ? 'crit' : 'teal'} />
      </div>

      {/* Analytics + Recent Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel
          title="Defects by Category"
          subtitle={`Average mission coverage: ${analytics.data?.inspection_coverage_pct ?? 0}%`}
          className="lg:col-span-2"
        >
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics.data?.defects_by_category || []}>
                <XAxis dataKey="category" stroke="#8D9CB1" fontSize={10} tickLine={false} />
                <YAxis stroke="#8D9CB1" fontSize={10} tickLine={false} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#121E30', borderColor: '#24344d', fontSize: '12px' }}
                />
                <Bar dataKey="count" radius={[3, 3, 0, 0]}>
                  {(analytics.data?.defects_by_category || []).map((_, idx) => (
                    <Cell key={idx} fill={idx % 2 === 0 ? '#45B8F5' : '#45D6B0'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Recent Operational Alerts" subtitle="Safety, navigation & mission events">
          <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
            {(events.data || []).map((ev) => (
              <div key={ev.id} className="p-2.5 rounded bg-aero-surface border border-white/5 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[10px] text-aero-accent">{ev.source}</span>
                  <StatusBadge status={ev.severity} />
                </div>
                <div className="text-aero-text font-medium mt-1">{ev.title}</div>
                <div className="text-aero-muted text-[11px] mt-0.5">{ev.message}</div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      {/* Fleet Status & Mission Activity */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <Panel title="Fleet Status" subtitle="Simulated & registered UAV units">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-white/10 text-aero-muted font-mono text-[10px] uppercase">
                  <th className="pb-2">Callsign</th>
                  <th className="pb-2">Model</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2">Battery</th>
                  <th className="pb-2">Mode</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {(fleet.data || []).map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 font-mono text-aero-accent">{u.callsign}</td>
                    <td className="py-2.5 text-aero-text">{u.model}</td>
                    <td className="py-2.5"><StatusBadge status={u.status} /></td>
                    <td className="py-2.5 font-mono">{u.battery_pct.toFixed(0)}%</td>
                    <td className="py-2.5 font-mono text-aero-muted">{u.flight_mode}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel title="Mission Activity" subtitle="Inspection missions across corridors">
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="border-b border-white/10 text-aero-muted font-mono text-[10px] uppercase">
                  <th className="pb-2">Mission</th>
                  <th className="pb-2">Priority</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2">Progress</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {(missions.data || []).map((m) => (
                  <tr key={m.id}>
                    <td className="py-2.5 font-medium text-aero-text">{m.name}</td>
                    <td className="py-2.5"><StatusBadge status={m.priority} /></td>
                    <td className="py-2.5"><StatusBadge status={m.status} /></td>
                    <td className="py-2.5 font-mono">{m.progress_pct.toFixed(0)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
