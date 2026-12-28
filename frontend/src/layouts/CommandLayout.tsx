import React, { useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity,
  Box,
  Cpu,
  FileText,
  GitCompare,
  Layers,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  Navigation,
  Plane,
  PlayCircle,
  ShieldCheck,
  X,
} from 'lucide-react';
import { useAuthStore } from '../store/authStore';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Mission Control', icon: LayoutDashboard },
  { to: '/missions', label: 'Mission Planning', icon: Map },
  { to: '/fleet/live', label: 'Live Telemetry', icon: Activity },
  { to: '/ai/detection', label: 'AI Defect Detection', icon: Cpu },
  { to: '/autonomy', label: 'Autonomous Nav', icon: Navigation },
  { to: '/safety', label: 'Safety Validation', icon: ShieldCheck },
  { to: '/assets', label: 'Infrastructure Assets', icon: Layers },
  { to: '/digital-twin', label: '3D Digital Twin', icon: Box },
  { to: '/analytics/change-detection', label: 'Change Detection', icon: GitCompare },
  { to: '/reports', label: 'Inspection Reports', icon: FileText },
  { to: '/fleet', label: 'UAV Fleet', icon: Plane },
  { to: '/simulation', label: 'Simulation Lab', icon: PlayCircle },
];

export function CommandLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout } = useAuthStore();
  const location = useLocation();

  const currentTitle = NAV_ITEMS.find((n) => location.pathname.startsWith(n.to))?.label || 'Command Center';

  return (
    <div className="min-h-screen bg-aero-bg text-aero-text flex">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div className="fixed inset-0 bg-black/60 z-30 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-60 bg-aero-surface border-r border-white/10 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded bg-aero-accent/20 border border-aero-accent/50 flex items-center justify-center text-aero-accent font-mono text-xs font-bold">
              AG
            </div>
            <div>
              <div className="text-xs font-bold tracking-widest uppercase text-aero-text">AERO-GRID</div>
              <div className="text-[10px] font-mono text-aero-muted">AUTONOMOUS UAV OS</div>
            </div>
          </div>
          <button className="lg:hidden text-aero-muted" onClick={() => setSidebarOpen(false)}>
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/fleet'}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-aero-accent/15 text-aero-accent border border-aero-accent/30'
                    : 'text-aero-muted hover:text-aero-text hover:bg-white/5 border border-transparent'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-white/10 bg-aero-bg/40">
          <div className="text-[11px] font-medium text-aero-text truncate">{user?.full_name || 'Operator'}</div>
          <div className="flex items-center justify-between mt-1">
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-aero-elevated text-aero-accent border border-white/10">
              {user?.role || 'OPERATOR'}
            </span>
            <button
              onClick={logout}
              className="flex items-center gap-1 text-[11px] text-aero-muted hover:text-aero-crit transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" />
              Sign out
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 px-4 lg:px-6 border-b border-white/10 bg-aero-surface/70 backdrop-blur flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button className="lg:hidden text-aero-muted hover:text-aero-text" onClick={() => setSidebarOpen(true)}>
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <div className="text-sm font-semibold text-aero-text">{currentTitle}</div>
              <div className="text-[10px] font-mono text-aero-muted">
                CORRIDOR: ALPHA 10 KM // ADAPTER: SIMULATED_MOCK (PX4 SITL READY)
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-aero-teal/10 border border-aero-teal/30 text-aero-teal text-[10px] font-mono">
              <span className="w-1.5 h-1.5 rounded-full bg-aero-teal animate-pulse" />
              SAFETY ENGINE ARMED
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
