import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { BellPlus, Eye, Plus, Sparkles, Star } from 'lucide-react';
import { api } from '../services/api';
import { ChangeBadge, DataModeBadge, formatLargeNum } from '../components/ui/Badges';
import { useAppStore } from '../store/useAppStore';

export const MarketWatchPage: React.FC = () => {
  const [filter, setFilter] = useState('');
  const [newSym, setNewSym] = useState('');
  const [alertSym, setAlertSym] = useState('RELIANCE.NS');
  const [alertType, setAlertType] = useState('pct_move');
  const [alertThreshold, setAlertThreshold] = useState('3.0');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const liveConnected = useAppStore((s) => s.liveConnected);

  const { data: searchData } = useQuery({
    queryKey: ['market-watch-stocks'],
    queryFn: () => api.searchStocks('', ''),
    refetchInterval: 30000,
  });

  const { data: overview } = useQuery({
    queryKey: ['market-overview'],
    queryFn: () => api.getOverview(false),
  });

  const { data: watchlistData } = useQuery({
    queryKey: ['watchlist'],
    queryFn: api.getWatchlist,
  });

  const { data: alertsData } = useQuery({
    queryKey: ['alerts'],
    queryFn: api.getAlerts,
  });

  const addWatchMutation = useMutation({
    mutationFn: (sym: string) => api.addToWatchlist(sym),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['watchlist'] });
      queryClient.invalidateQueries({ queryKey: ['market-watch-stocks'] });
      setNewSym('');
    },
  });

  const removeWatchMutation = useMutation({
    mutationFn: (sym: string) => api.removeFromWatchlist(sym),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['watchlist'] }),
  });

  const createAlertMutation = useMutation({
    mutationFn: () => api.createAlert(alertSym, alertType, parseFloat(alertThreshold) || 3.0),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  });

  const watchSymbols = new Set((watchlistData?.items || []).map((w: any) => w.symbol));
  const stocksMap = new Map<string, any>();
  for (const listKey of ['gainers', 'losers', 'most_active']) {
    for (const s of overview?.movers?.[listKey] || []) {
      stocksMap.set(s.symbol, s);
    }
  }
  const baseRows = (searchData?.results || []).map((r: any) => ({ ...r, ...(stocksMap.get(r.symbol) || {}) }));
  const filtered = baseRows.filter(
    (r: any) =>
      !filter.trim() ||
      r.symbol.toLowerCase().includes(filter.toLowerCase()) ||
      r.company_name.toLowerCase().includes(filter.toLowerCase()) ||
      r.sector.toLowerCase().includes(filter.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Live Market Watch & Alert Rules</h1>
          <p className="text-sm text-slate-400">
            Stream: {liveConnected ? 'WebSocket Active' : 'Periodic Refresh (30s)'} • Yahoo Finance quotes are labeled delayed where applicable
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (newSym.trim()) addWatchMutation.mutate(newSym.trim().toUpperCase());
          }}
          className="flex gap-2"
        >
          <input
            value={newSym}
            onChange={(e) => setNewSym(e.target.value)}
            placeholder="Add ticker (e.g. AAPL, SBIN.NS)"
            className="px-3 py-2 rounded-lg text-sm bg-white dark:bg-navy-900 border border-slate-200 dark:border-slate-700"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold"
          >
            <Plus className="w-4 h-4" /> Track Stock
          </button>
        </form>
      </div>

      {/* Alert Rule Creator */}
      <div className="terminal-card p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-electric-cyan">
          <BellPlus className="w-4 h-4" /> Configure Movement Alert
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <input
            value={alertSym}
            onChange={(e) => setAlertSym(e.target.value.toUpperCase())}
            className="px-3 py-1.5 rounded-lg text-xs bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 w-36"
            placeholder="Symbol"
          />
          <select
            value={alertType}
            onChange={(e) => setAlertType(e.target.value)}
            className="px-3 py-1.5 rounded-lg text-xs bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
          >
            <option value="pct_move">Price Move &gt;= %</option>
            <option value="volume_spike">Volume &gt;= Nx Avg</option>
            <option value="significant_news">Significant News Score</option>
          </select>
          <input
            type="number"
            step="0.5"
            value={alertThreshold}
            onChange={(e) => setAlertThreshold(e.target.value)}
            className="px-3 py-1.5 rounded-lg text-xs bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 w-24"
          />
          <button
            onClick={() => createAlertMutation.mutate()}
            className="px-3.5 py-1.5 rounded-lg bg-electric-cyan text-navy-950 text-xs font-bold"
          >
            Save Alert Rule
          </button>
        </div>
        <div className="text-xs text-slate-400">
          Active rules: <strong>{alertsData?.alerts?.length ?? 0}</strong>
        </div>
      </div>

      {/* Market Table */}
      <div className="terminal-card p-4 space-y-3">
        <input
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          placeholder="Filter table by symbol, company, or sector..."
          className="w-full max-w-sm px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider">
              <tr>
                <th className="py-2.5 px-2">Watch</th>
                <th className="py-2.5 px-2">Symbol</th>
                <th className="py-2.5 px-2">Company</th>
                <th className="py-2.5 px-2">Sector</th>
                <th className="py-2.5 px-2 text-right">Price</th>
                <th className="py-2.5 px-2 text-right">Move %</th>
                <th className="py-2.5 px-2 text-right">Volume</th>
                <th className="py-2.5 px-2 text-right">Market Cap</th>
                <th className="py-2.5 px-2">Mode</th>
                <th className="py-2.5 px-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/60 dark:divide-slate-800/60">
              {filtered.map((s: any) => {
                const watched = watchSymbols.has(s.symbol);
                return (
                  <tr key={s.symbol} className="hover:bg-slate-50 dark:hover:bg-navy-850/60">
                    <td className="py-2.5 px-2">
                      <button
                        onClick={() => (watched ? removeWatchMutation.mutate(s.symbol) : addWatchMutation.mutate(s.symbol))}
                        className={`${watched ? 'text-amber-400' : 'text-slate-500 hover:text-amber-300'}`}
                        title={watched ? 'Remove from watchlist' : 'Add to watchlist'}
                      >
                        <Star className="w-4 h-4" fill={watched ? 'currentColor' : 'none'} />
                      </button>
                    </td>
                    <td className="py-2.5 px-2 font-mono font-bold">{s.symbol}</td>
                    <td className="py-2.5 px-2">{s.company_name}</td>
                    <td className="py-2.5 px-2 text-slate-400">{s.sector}</td>
                    <td className="py-2.5 px-2 text-right font-mono">{s.current_price?.toLocaleString() ?? '—'}</td>
                    <td className="py-2.5 px-2 text-right">
                      <ChangeBadge pct={s.pct_change} />
                    </td>
                    <td className="py-2.5 px-2 text-right font-mono">{s.volume ? s.volume.toLocaleString() : '—'}</td>
                    <td className="py-2.5 px-2 text-right font-mono">{formatLargeNum(s.market_cap, s.currency)}</td>
                    <td className="py-2.5 px-2"><DataModeBadge mode={s.data_mode} /></td>
                    <td className="py-2.5 px-2 text-right space-x-2">
                      <button
                        onClick={() => navigate(`/stock-analysis?symbol=${encodeURIComponent(s.symbol)}`)}
                        className="inline-flex items-center gap-1 text-electric-cyan hover:underline"
                      >
                        <Eye className="w-3.5 h-3.5" /> Inspect
                      </button>
                      <button
                        onClick={async () => {
                          const inv = await api.createInvestigation(s.symbol, '1D', false);
                          navigate(`/investigations/${inv.id}`);
                        }}
                        className="inline-flex items-center gap-1 text-electric-violet hover:underline"
                      >
                        <Sparkles className="w-3.5 h-3.5" /> Investigate
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
