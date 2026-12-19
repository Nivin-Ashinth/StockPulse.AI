import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Plus, Sparkles, Star, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { CardSkeleton, ChangeBadge, DataModeBadge } from '../components/ui/Badges';

export const WatchlistPage: React.FC = () => {
  const [symbol, setSymbol] = useState('');
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['watchlist'],
    queryFn: api.getWatchlist,
  });

  const { data: alertsData } = useQuery({
    queryKey: ['alerts'],
    queryFn: api.getAlerts,
  });

  const addMutation = useMutation({
    mutationFn: (sym: string) => api.addToWatchlist(sym),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['watchlist'] });
      setSymbol('');
    },
  });

  const removeMutation = useMutation({
    mutationFn: (sym: string) => api.removeFromWatchlist(sym),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['watchlist'] }),
  });

  const deleteAlertMutation = useMutation({
    mutationFn: (id: number) => api.deleteAlert(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  });

  const items = data?.items || [];
  const alerts = alertsData?.alerts || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Star className="w-6 h-6 text-amber-400" /> Personal Watchlist & Alerts
          </h1>
          <p className="text-sm text-slate-400">Monitor priority equities and manage automated trigger rules</p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (symbol.trim()) addMutation.mutate(symbol.trim().toUpperCase());
          }}
          className="flex gap-2"
        >
          <input
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            placeholder="Add symbol (e.g. TCS.NS)"
            className="px-3 py-2 rounded-lg text-sm bg-white dark:bg-navy-900 border border-slate-200 dark:border-slate-700"
          />
          <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold">
            <Plus className="w-4 h-4" /> Add
          </button>
        </form>
      </div>

      {isLoading ? (
        <CardSkeleton className="h-48" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {items.map((item: any) => (
            <div key={item.symbol} className="terminal-card-hover p-4 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold">{item.symbol}</span>
                    <DataModeBadge mode={item.data_mode} />
                  </div>
                  <div className="text-xs text-slate-400">{item.company_name}</div>
                </div>
                <button onClick={() => removeMutation.mutate(item.symbol)} className="text-slate-500 hover:text-rose-400">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-lg font-mono font-bold">{item.current_price?.toLocaleString()}</span>
                <ChangeBadge pct={item.pct_change} />
              </div>
              <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
                <button
                  onClick={() => navigate(`/stock-analysis?symbol=${encodeURIComponent(item.symbol)}`)}
                  className="text-electric-cyan hover:underline"
                >
                  Open Chart →
                </button>
                <button
                  onClick={async () => {
                    const inv = await api.createInvestigation(item.symbol, '1D', false);
                    navigate(`/investigations/${inv.id}`);
                  }}
                  className="inline-flex items-center gap-1 text-electric-violet font-semibold hover:underline"
                >
                  <Sparkles className="w-3.5 h-3.5" /> Investigate
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="terminal-card p-5 space-y-3">
        <h2 className="text-base font-semibold">Configured Movement Alert Rules</h2>
        {alerts.length === 0 ? (
          <p className="text-xs text-slate-400">No alert rules configured. Create rules on the Market Watch page.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {alerts.map((a: any) => (
              <div key={a.id} className="p-3 rounded-lg bg-slate-50 dark:bg-navy-850 flex items-center justify-between text-xs">
                <div>
                  <div className="font-bold">{a.symbol}</div>
                  <div className="text-slate-400">
                    {a.alert_type} ≥ {a.threshold_value}
                  </div>
                </div>
                <button onClick={() => deleteAlertMutation.mutate(a.id)} className="text-slate-400 hover:text-rose-400">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
