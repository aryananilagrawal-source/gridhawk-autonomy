import React from 'react';

interface CorridorMapProps {
  waypoints?: { lat: number; lon: number; label?: string }[];
  uavPos?: { lat: number; lon: number; heading?: number } | null;
  plannedPath?: [number, number][];
  actualPath?: [number, number][];
  obstacles?: { lat: number; lon: number; type?: string; radius_m?: number }[];
  assets?: { lat: number; lon: number; asset_code: string; health_status: string }[];
  height?: number;
}

/**
 * Deterministic tactical geospatial corridor viewer.
 * Projects lat/lon coordinates into a precision SVG tactical radar/corridor viewport
 * so it works 100% reliably offline or online without external tile-server failures.
 */
export function CorridorMap({
  waypoints = [],
  uavPos,
  plannedPath = [],
  actualPath = [],
  obstacles = [],
  assets = [],
  height = 340,
}: CorridorMapProps) {
  const allPts: [number, number][] = [
    ...waypoints.map((w) => [w.lat, w.lon] as [number, number]),
    ...plannedPath,
    ...actualPath,
    ...assets.map((a) => [a.lat, a.lon] as [number, number]),
    ...(uavPos ? [[uavPos.lat, uavPos.lon] as [number, number]] : []),
  ];

  const minLat = allPts.length ? Math.min(...allPts.map((p) => p[0])) - 0.008 : 37.415;
  const maxLat = allPts.length ? Math.max(...allPts.map((p) => p[0])) + 0.008 : 37.510;
  const minLon = allPts.length ? Math.min(...allPts.map((p) => p[1])) - 0.008 : -122.092;
  const maxLon = allPts.length ? Math.max(...allPts.map((p) => p[1])) + 0.008 : -122.025;

  const W = 800;
  const H = height;
  const project = (lat: number, lon: number): [number, number] => {
    const x = ((lon - minLon) / Math.max(1e-6, maxLon - minLon)) * (W - 80) + 40;
    const y = H - (((lat - minLat) / Math.max(1e-6, maxLat - minLat)) * (H - 60) + 30);
    return [x, y];
  };

  const toPoly = (pts: [number, number][]) =>
    pts.map(([lat, lon]) => project(lat, lon).join(',')).join(' ');

  return (
    <div className="relative bg-[#060A13] border border-white/10 rounded-lg overflow-hidden">
      <div className="absolute top-2.5 left-3 z-10 flex items-center gap-3 text-[10px] font-mono text-aero-muted bg-aero-bg/80 px-2.5 py-1 rounded border border-white/10">
        <span className="flex items-center gap-1"><span className="w-2 h-0.5 bg-aero-accent inline-block" /> Planned</span>
        <span className="flex items-center gap-1"><span className="w-2 h-0.5 bg-aero-teal inline-block" /> Actual</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-aero-crit inline-block" /> Obstacle</span>
        <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-aero-warn inline-block" /> Asset Alert</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ height }}>
        {/* Tactical Grid */}
        {Array.from({ length: 9 }).map((_, i) => (
          <line
            key={`gx-${i}`}
            x1={(W / 8) * i}
            y1={0}
            x2={(W / 8) * i}
            y2={H}
            stroke="rgba(255,255,255,0.04)"
            strokeWidth={1}
          />
        ))}
        {Array.from({ length: 6 }).map((_, i) => (
          <line
            key={`gy-${i}`}
            x1={0}
            y1={(H / 5) * i}
            x2={W}
            y2={(H / 5) * i}
            stroke="rgba(255,255,255,0.04)"
            strokeWidth={1}
          />
        ))}

        {/* Planned Route */}
        {plannedPath.length > 1 && (
          <polyline
            fill="none"
            stroke="#45B8F5"
            strokeWidth={2}
            strokeDasharray="6 4"
            points={toPoly(plannedPath)}
          />
        )}

        {/* Actual Flown Route */}
        {actualPath.length > 1 && (
          <polyline fill="none" stroke="#45D6B0" strokeWidth={2.5} points={toPoly(actualPath)} />
        )}

        {/* Assets */}
        {assets.map((a) => {
          const [x, y] = project(a.lat, a.lon);
          const color =
            a.health_status === 'CRITICAL'
              ? '#EF6464'
              : a.health_status === 'MAJOR_DEFECT' || a.health_status === 'MINOR_DEFECT'
              ? '#F2B84B'
              : '#45D6B0';
          return (
            <g key={a.asset_code}>
              <rect x={x - 4} y={y - 4} width={8} height={8} fill={color} opacity={0.85} rx={1.5} />
              <text x={x + 8} y={y + 3} fill="#8D9CB1" fontSize="9" fontFamily="JetBrains Mono, monospace">
                {a.asset_code}
              </text>
            </g>
          );
        })}

        {/* Waypoints */}
        {waypoints.map((wp, idx) => {
          const [x, y] = project(wp.lat, wp.lon);
          return (
            <g key={`wp-${idx}`}>
              <circle cx={x} cy={y} r={4} fill="#080D18" stroke="#45B8F5" strokeWidth={1.5} />
              {wp.label && (
                <text x={x - 6} y={y - 8} fill="#E9F0FA" fontSize="9" fontFamily="JetBrains Mono, monospace">
                  {wp.label}
                </text>
              )}
            </g>
          );
        })}

        {/* Obstacles */}
        {obstacles.map((obs, idx) => {
          const [x, y] = project(obs.lat, obs.lon);
          return (
            <g key={`obs-${idx}`}>
              <circle cx={x} cy={y} r={14} fill="rgba(239,100,100,0.18)" stroke="#EF6464" strokeWidth={1.5} strokeDasharray="3 2" />
              <circle cx={x} cy={y} r={4} fill="#EF6464" />
              <text x={x + 16} y={y + 3} fill="#EF6464" fontSize="9" fontFamily="JetBrains Mono, monospace">
                {obs.type || 'OBSTACLE'}
              </text>
            </g>
          );
        })}

        {/* Active UAV Marker */}
        {uavPos && (() => {
          const [ux, uy] = project(uavPos.lat, uavPos.lon);
          return (
            <g transform={`translate(${ux}, ${uy}) rotate(${uavPos.heading || 0})`}>
              <circle r={12} fill="rgba(69,184,245,0.18)" />
              <polygon points="0,-8 6,6 0,3 -6,6" fill="#45B8F5" stroke="#E9F0FA" strokeWidth={1} />
            </g>
          );
        })()}
      </svg>
    </div>
  );
}
