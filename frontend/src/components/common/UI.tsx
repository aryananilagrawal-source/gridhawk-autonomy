import React from 'react';

export function Panel({
  title,
  subtitle,
  action,
  children,
  className = '',
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`bg-aero-panel border border-white/10 rounded-lg overflow-hidden ${className}`}>
      {(title || action) && (
        <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between gap-3 bg-aero-surface/60">
          <div>
            {title && <h3 className="text-xs font-semibold uppercase tracking-wider text-aero-text">{title}</h3>}
            {subtitle && <p className="text-[11px] text-aero-muted mt-0.5">{subtitle}</p>}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </div>
      )}
      <div className="p-4">{children}</div>
    </div>
  );
}

export function MetricCard({
  label,
  value,
  sub,
  tone = 'default',
}: {
  label: string;
  value: string | number;
  sub?: string;
  tone?: 'default' | 'accent' | 'teal' | 'warn' | 'crit';
}) {
  const toneColor = {
    default: 'text-aero-text',
    accent: 'text-aero-accent',
    teal: 'text-aero-teal',
    warn: 'text-aero-warn',
    crit: 'text-aero-crit',
  }[tone];

  return (
    <div className="bg-aero-panel border border-white/10 rounded-lg px-4 py-3">
      <div className="text-[11px] font-medium uppercase tracking-wider text-aero-muted">{label}</div>
      <div className={`text-2xl font-semibold font-mono mt-1 ${toneColor}`}>{value}</div>
      {sub && <div className="text-[11px] text-aero-muted mt-1">{sub}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = status.toUpperCase();
  let cls = 'bg-slate-500/15 text-slate-300 border-slate-500/30';
  if (['AVAILABLE', 'HEALTHY', 'APPROVED', 'COMPLETED', 'CONFIRMED', 'RESOLVED', 'GNSS_FIX'].includes(s)) {
    cls = 'bg-aero-teal/15 text-aero-teal border-aero-teal/30';
  } else if (['RUNNING', 'ON_MISSION', 'VALIDATED', 'VIO_ACTIVE', 'SLAM_ACTIVE', 'CHARGING'].includes(s)) {
    cls = 'bg-aero-accent/15 text-aero-accent border-aero-accent/30';
  } else if (['MINOR', 'MINOR_DEFECT', 'UNDER_OBSERVATION', 'PAUSED', 'PENDING', 'REQUIRES_REPLANNING', 'GNSS_DEGRADED', 'MAJOR', 'MAJOR_DEFECT'].includes(s)) {
    cls = 'bg-aero-warn/15 text-aero-warn border-aero-warn/30';
  } else if (['CRITICAL', 'EMERGENCY', 'EMERGENCY_ACTION', 'REJECTED', 'ABORTED', 'FAILED', 'MAINTENANCE', 'LOCALIZATION_LOST'].includes(s)) {
    cls = 'bg-aero-crit/15 text-aero-crit border-aero-crit/30';
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[10px] font-mono font-medium uppercase rounded border ${cls}`}>
      {status}
    </span>
  );
}

export function LoadingState({ label = 'Loading telemetry & records...' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center py-12 text-xs font-mono text-aero-muted">
      <span className="w-2 h-2 rounded-full bg-aero-accent animate-ping mr-2.5" />
      {label}
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="bg-aero-crit/10 border border-aero-crit/30 text-aero-crit rounded-lg p-4 text-xs font-mono">
      ERROR: {message}
    </div>
  );
}
