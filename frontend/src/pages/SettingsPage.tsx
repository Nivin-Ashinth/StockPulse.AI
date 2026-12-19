import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { LogOut, Server, Settings as SettingsIcon, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import { useAppStore } from '../store/useAppStore';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme, user, setAuth } = useAppStore();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('analyst@stockpulse.ai');
  const [password, setPassword] = useState('StockPulse@2026');
  const [fullName, setFullName] = useState('');
  const [authErr, setAuthErr] = useState('');

  const [thresholdPct, setThresholdPct] = useState(String(user?.movement_threshold_pct ?? 3.0));
  const [volMult, setVolMult] = useState(String(user?.volume_multiplier_threshold ?? 2.0));
  const [defaultExch, setDefaultExch] = useState(user?.default_exchange ?? 'NSE');
  const [savedMsg, setSavedMsg] = useState('');

  const { data: health } = useQuery({
    queryKey: ['system-health'],
    queryFn: api.health,
  });

  const authMutation = useMutation({
    mutationFn: () =>
      mode === 'login' ? api.login(email, password) : api.register(email, fullName, password),
    onSuccess: (res) => {
      setAuth(res.access_token, res.user);
      setAuthErr('');
    },
    onError: (err: any) => setAuthErr(err.message),
  });

  const prefMutation = useMutation({
    mutationFn: () =>
      api.updatePreferences({
        theme_preference: theme,
        default_exchange: defaultExch,
        movement_threshold_pct: parseFloat(thresholdPct) || 3.0,
        volume_multiplier_threshold: parseFloat(volMult) || 2.0,
      }),
    onSuccess: (updated) => {
      if (user) {
        setAuth(useAppStore.getState().token, updated);
      }
      setSavedMsg('Preferences saved to database.');
    },
  });

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <SettingsIcon className="w-6 h-6 text-electric-cyan" /> Platform Settings & Authentication
        </h1>
        <p className="text-sm text-slate-400">
          Manage your analyst account, movement detection thresholds, theme, and inspect backend diagnostics
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Auth Card */}
        <div className="terminal-card p-5 space-y-4">
          <div className="flex items-center gap-2 text-base font-semibold">
            <ShieldCheck className="w-5 h-5 text-electric-cyan" />
            {user ? 'Signed In Analyst' : 'Sign In / Register'}
          </div>

          {user ? (
            <div className="space-y-3 text-sm">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-navy-850">
                <div className="font-semibold">{user.full_name}</div>
                <div className="text-xs text-slate-400">{user.email} • Role: {user.role}</div>
              </div>
              <button
                onClick={() => setAuth(null, null)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-rose-500/40 text-rose-400 text-xs font-semibold"
              >
                <LogOut className="w-4 h-4" /> Sign Out
              </button>
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                authMutation.mutate();
              }}
              className="space-y-3"
            >
              <div className="flex gap-2 text-xs">
                <button
                  type="button"
                  onClick={() => setMode('login')}
                  className={`px-3 py-1 rounded ${mode === 'login' ? 'bg-electric-blue text-white' : 'bg-navy-850 text-slate-400'}`}
                >
                  Login
                </button>
                <button
                  type="button"
                  onClick={() => setMode('register')}
                  className={`px-3 py-1 rounded ${mode === 'register' ? 'bg-electric-blue text-white' : 'bg-navy-850 text-slate-400'}`}
                >
                  Register
                </button>
              </div>
              {mode === 'register' && (
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Full Name"
                  required
                  className="w-full px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
                />
              )}
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email"
                required
                className="w-full px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
              />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
                required
                className="w-full px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
              />
              {authErr && <div className="text-xs text-rose-400">{authErr}</div>}
              <button
                type="submit"
                disabled={authMutation.isPending}
                className="w-full py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold"
              >
                {mode === 'login' ? 'Sign In (Demo Credentials Pre-filled)' : 'Create Account'}
              </button>
            </form>
          )}
        </div>

        {/* Preferences Card */}
        <div className="terminal-card p-5 space-y-4">
          <div className="text-base font-semibold">Workspace & Detection Preferences</div>
          <div className="space-y-3 text-sm">
            <div>
              <label className="text-xs text-slate-400">Theme</label>
              <div className="flex gap-2 mt-1">
                {(['dark', 'light'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTheme(t)}
                    className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold capitalize ${
                      theme === t ? 'bg-electric-cyan text-navy-950' : 'bg-slate-100 dark:bg-navy-850 text-slate-400'
                    }`}
                  >
                    {t} Mode
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400">Move Threshold (%)</label>
                <input
                  type="number"
                  step="0.5"
                  value={thresholdPct}
                  onChange={(e) => setThresholdPct(e.target.value)}
                  className="w-full mt-1 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 text-sm"
                />
              </div>
              <div>
                <label className="text-xs text-slate-400">Volume Spike (x Avg)</label>
                <input
                  type="number"
                  step="0.5"
                  value={volMult}
                  onChange={(e) => setVolMult(e.target.value)}
                  className="w-full mt-1 px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="text-xs text-slate-400">Default Exchange</label>
              <select
                value={defaultExch}
                onChange={(e) => setDefaultExch(e.target.value)}
                className="w-full mt-1 px-3 py-2 rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 text-sm"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
                <option value="NASDAQ">NASDAQ</option>
                <option value="NYSE">NYSE</option>
              </select>
            </div>

            <button
              onClick={() => prefMutation.mutate()}
              className="px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold"
            >
              Save Preferences
            </button>
            {savedMsg && <div className="text-xs text-market-up">{savedMsg}</div>}
          </div>
        </div>
      </div>

      {/* System Diagnostics */}
      <div className="terminal-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Server className="w-4 h-4 text-electric-cyan" /> Backend System Health
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
            <div className="text-slate-400">API Status</div>
            <div className="font-mono font-bold text-market-up">{health?.status?.toUpperCase() || 'CHECKING'}</div>
          </div>
          <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
            <div className="text-slate-400">Data Mode</div>
            <div className="font-mono font-bold">{health?.data_mode || '—'}</div>
          </div>
          <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
            <div className="text-slate-400">Cache Backend</div>
            <div className="font-mono font-bold">{health?.cache_backend || '—'}</div>
          </div>
          <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
            <div className="text-slate-400">LLM Provider</div>
            <div className="font-mono font-bold">{health?.llm_provider || 'none'}</div>
          </div>
        </div>
      </div>
    </div>
  );
};
