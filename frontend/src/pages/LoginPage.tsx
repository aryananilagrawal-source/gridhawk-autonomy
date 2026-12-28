import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { useAuthStore } from '../store/authStore';
import type { User } from '../types';

export function LoginPage() {
  const [email, setEmail] = useState('operator@aerogrid.io');
  const [password, setPassword] = useState('AeroGrid2026!');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const setAuth = useAuthStore((s) => s.setAuth);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post<{ access_token: string; user: User }>('/auth/login', { email, password });
      setAuth(res.access_token, res.user);
      navigate('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-aero-bg flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-aero-panel border border-white/10 rounded-lg p-6 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-10 h-10 rounded bg-aero-accent/15 border border-aero-accent/40 flex items-center justify-center text-aero-accent">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-wider uppercase text-aero-text">AERO-GRID COMMAND</h1>
            <p className="text-xs font-mono text-aero-muted">Autonomous Infrastructure Inspection OS</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-[11px] font-mono uppercase text-aero-muted mb-1.5">Operator Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="w-full bg-aero-bg border border-white/15 rounded px-3 py-2 text-sm text-aero-text focus:outline-none focus:border-aero-accent"
            />
          </div>
          <div>
            <label className="block text-[11px] font-mono uppercase text-aero-muted mb-1.5">Passcode</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full bg-aero-bg border border-white/15 rounded px-3 py-2 text-sm text-aero-text focus:outline-none focus:border-aero-accent"
            />
          </div>

          {error && (
            <div className="text-xs font-mono text-aero-crit bg-aero-crit/10 border border-aero-crit/30 rounded px-3 py-2">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-aero-accent hover:bg-aero-accent/90 text-aero-bg font-semibold text-xs uppercase tracking-wider py-2.5 rounded transition-colors disabled:opacity-50"
          >
            {loading ? 'Authenticating...' : 'Authenticate & Enter Command'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-white/10 text-[11px] font-mono text-aero-muted space-y-1">
          <div>Demo Operator: operator@aerogrid.io / AeroGrid2026!</div>
          <div>Demo Admin: admin@aerogrid.io / AeroGridAdmin2026!</div>
        </div>
      </div>
    </div>
  );
}
