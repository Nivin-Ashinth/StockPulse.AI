import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Activity, AlertTriangle, ArrowRight, CheckCircle2, Flame, Newspaper, Radar, RefreshCw, Sparkles, TrendingDown, TrendingUp } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, ChangeBadge, DataModeBadge } from '../components/ui/Badges';
import { useAppStore } from '../store/useAppStore';

const TOP_INDEX_SYMBOLS = ['^NSEI', '^BSESN', '^NSEBANK', '^INDIAVIX', '^CNXIT', '^CNXAUTO'];

export const OverviewPage: React.FC = () => {
  const [moverTab, setMoverTab] = useState<'gainers' | 'losers' | 'most_active' | 'unusual_volume' | 'significant_movements'>('gainers');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const setSelectedSymbol = useAppStore((s) => s.setSelectedSymbol);

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['market-overview'],
    queryFn: () => api.getOverview(false),
    refetchInterval: 60000,
  });

  const scanMutation = useMutation({
    mutationFn: () => api.triggerScan(true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['market-overview'] });
      queryClient.invalidateQueries({ queryKey: ['investigations'] });
    },
  });

  const refreshMarketMutation = useMutation({
    mutationFn: () => api.getOverview(true),
    onSuccess: (fresh) => {
      queryClient.setQueryData(['market-overview'], fresh);
    },
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => <CardSkeleton key={i} className="h-28" />)}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <CardSkeleton className="h-80 lg:col-span-2" />
          <CardSkeleton className="h-80" />
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="terminal-card p-8 text-center space-y-3">
        <AlertTriangle className="w-8 h-8 text-amber-400 mx-auto" />
        <h3 className="text-lg font-semibold">Unable to load market overview</h3>
        <button onClick={() => refetch()} className="px-4 py-2 rounded-lg bg-electric-blue text-white text-sm">
          Retry Connection
        </button>
      </div>
    );
  }

  const allIndices = data.indices || [];
  const topIndices = TOP_INDEX_SYMBOLS.map((sym) => allIndices.find((i: any) => i.symbol === sym)).filter(Boolean);
  const stats = data.stats || {};
  const movers = data.movers || {};
  const moverList = movers[moverTab] || [];
  const recentInvs = data.recent_investigations || [];

  const chartData = [...(movers.gainers || []).slice(0, 4), ...(movers.losers || []).slice(0, 4)].map((s: any) => ({
    symbol: s.symbol.replace('.NS', ''),
    pct_change: s.pct_change,
    volume_ratio: s.volume_ratio,
  }));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Market Intelligence Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time movement surveillance, benchmark indices, and multi-agent AI explanations
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => refreshMarketMutation.mutate()}
            disabled={refreshMarketMutation.isPending || isFetching}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 hover:border-electric-cyan text-sm font-medium transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${refreshMarketMutation.isPending ? 'animate-spin' : ''}`} />
            Sync Live Quotes
          </button>
          <button
            onClick={() => scanMutation.mutate()}
            disabled={scanMutation.isPending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-electric-blue to-electric-cyan text-white text-sm font-semibold shadow-lg shadow-electric-blue/20 hover:opacity-95 disabled:opacity-60"
          >
            <Radar className={`w-4 h-4 ${scanMutation.isPending ? 'animate-spin' : ''}`} />
            {scanMutation.isPending ? 'Scanning & Investigating...' : 'Run Movement Scan'}
          </button>
        </div>
      </div>

      {scanMutation.data && (
        <div className="terminal-card p-3.5 border-electric-cyan/40 bg-electric-cyan/5 flex items-center justify-between text-sm">
          <span>
            Scanned <strong>{scanMutation.data.scanned_stocks}</strong> stocks —{' '}
            <strong>{scanMutation.data.new_significant_movements}</strong> new significant movements detected.
          </span>
          {scanMutation.data.triggered_investigations?.length > 0 && (
            <button
              onClick={() => navigate(`/investigations/${scanMutation.data.triggered_investigations[0]}`)}
              className="text-electric-cyan font-semibold inline-flex items-center gap-1 hover:underline"
            >
              View Auto-Investigation <ArrowRight className="w-4 h-4" />
            </button>
          )}
        </div>
      )}

      {/* Top 6 Benchmark Index Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3.5">
        {topIndices.map((idx: any, i: number) => (
          <motion.div
            key={idx.symbol}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }}
            className="terminal-card-hover p-3.5 space-y-2"
          >
            <div className="flex items-center justify-between gap-1">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400 truncate">{idx.name}</span>
              <DataModeBadge mode={idx.data_mode} />
            </div>
            <div className="text-lg font-bold font-mono tabular-nums">
              {idx.value?.toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </div>
            <div className="flex items-center justify-between">
              <ChangeBadge pct={idx.change_pct} />
              <span className="text-[10px] text-slate-400">
                {idx.last_updated ? new Date(idx.last_updated).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'}
              </span>
            </div>
          </motion.div>
        ))}
      </div>

      {/* 5 Platform KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3.5">
        <div className="terminal-card p-4 flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-electric-blue/15 text-electric-blue"><Activity className="w-5 h-5" /></div>
          <div>
            <div className="text-xs text-slate-400">Stocks Monitored</div>
            <div className="text-xl font-bold font-mono">{stats.total_stocks_monitored ?? 0}</div>
          </div>
        </div>
        <div className="terminal-card p-4 flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-amber-500/15 text-amber-400"><Flame className="w-5 h-5" /></div>
          <div>
            <div className="text-xs text-slate-400">Significant Moves</div>
            <div className="text-xl font-bold font-mono">{stats.significant_movements_today ?? 0}</div>
          </div>
        </div>
        <div className="terminal-card p-4 flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-electric-violet/15 text-electric-violet"><Sparkles className="w-5 h-5" /></div>
          <div>
            <div className="text-xs text-slate-400">AI Investigations</div>
            <div className="text-xl font-bold font-mono">{stats.investigations_completed ?? 0}</div>
          </div>
        </div>
        <div className="terminal-card p-4 flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-market-up/15 text-market-up"><TrendingUp className="w-5 h-5" /></div>
          <div>
            <div className="text-xs text-slate-400">Positive News</div>
            <div className="text-xl font-bold font-mono">{stats.positive_news_events ?? 0}</div>
          </div>
        </div>
        <div className="terminal-card p-4 flex items-center gap-3">
          <div className="p-2.5 rounded-lg bg-market-down/15 text-market-down"><TrendingDown className="w-5 h-5" /></div>
          <div>
            <div className="text-xs text-slate-400">Negative News</div>
            <div className="text-xl font-bold font-mono">{stats.negative_news_events ?? 0}</div>
          </div>
        </div>
      </div>

      {/* Chart + Movers Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="terminal-card p-5 xl:col-span-2 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold">Session Price Movement Dispersion</h2>
              <p className="text-xs text-slate-400">Percentage return across top gainers and losers</p>
            </div>
          </div>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="symbol" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} unit="%" />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8, color: '#f8fafc' }}
                  formatter={(v: any) => [`${Number(v).toFixed(2)}%`, 'Move']}
                />
                <Bar dataKey="pct_change" radius={[6, 6, 0, 0]}>
                  {chartData.map((entry: any, idx: number) => (
                    <Cell key={idx} fill={entry.pct_change >= 0 ? '#10b981' : '#ef4444'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Market Movers Panel */}
        <div className="terminal-card p-5 flex flex-col">
          <h2 className="text-base font-semibold mb-3">Market Movers</h2>
          <div className="flex flex-wrap gap-1.5 mb-4">
            {[
              { key: 'gainers', label: 'Gainers' },
              { key: 'losers', label: 'Losers' },
              { key: 'most_active', label: 'Active' },
              { key: 'unusual_volume', label: 'Vol Spike' },
              { key: 'significant_movements', label: '>3% / 2x' },
            ].map((t) => (
              <button
                key={t.key}
                onClick={() => setMoverTab(t.key as any)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-colors ${
                  moverTab === t.key
                    ? 'bg-electric-blue text-white'
                    : 'bg-slate-100 dark:bg-navy-850 text-slate-500 dark:text-slate-400 hover:text-white'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="space-y-2.5 flex-1 overflow-y-auto">
            {moverList.length === 0 ? (
              <div className="text-xs text-slate-400 py-8 text-center">No stocks matched this filter in the current session.</div>
            ) : (
              moverList.map((s: any) => (
                <div
                  key={s.symbol}
                  onClick={() => {
                    setSelectedSymbol(s.symbol);
                    navigate(`/stock-analysis?symbol=${encodeURIComponent(s.symbol)}`);
                  }}
                  className="p-2.5 rounded-lg bg-slate-50 dark:bg-navy-850 hover:border-electric-cyan/40 border border-transparent cursor-pointer flex items-center justify-between"
                >
                  <div className="min-w-0">
                    <div className="text-sm font-semibold truncate">{s.symbol}</div>
                    <div className="text-[11px] text-slate-400 truncate">{s.company_name}</div>
                  </div>
                  <div className="text-right shrink-0 ml-2 space-y-0.5">
                    <div className="text-xs font-mono font-semibold">{s.current_price?.toLocaleString()}</div>
                    <ChangeBadge pct={s.pct_change} />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Recent AI Investigations */}
      <div className="terminal-card p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-semibold">Recent AI Movement Investigations</h2>
            <p className="text-xs text-slate-400">Multi-agent synthesis reports linking price moves to fundamentals, news, sector & macro catalysts</p>
          </div>
          <button
            onClick={() => navigate('/investigations')}
            className="text-xs font-semibold text-electric-cyan hover:underline inline-flex items-center gap-1"
          >
            All Reports <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>

        {recentInvs.length === 0 ? (
          <div className="p-8 text-center space-y-3 border border-dashed border-slate-700/60 rounded-xl">
            <Newspaper className="w-8 h-8 text-electric-cyan mx-auto" />
            <p className="text-sm text-slate-400">
              No investigations generated yet. Click <strong>Run Movement Scan</strong> above or analyze any stock to trigger the 10-agent pipeline.
            </p>
            <button
              onClick={() => navigate('/stock-analysis?symbol=RELIANCE.NS')}
              className="px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-medium"
            >
              Analyze Reliance Industries
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {recentInvs.map((inv: any) => (
              <div key={inv.id} className="terminal-card-hover p-4 flex flex-col justify-between space-y-3">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="text-sm font-bold">{inv.symbol}</span>
                      <span className="text-xs text-slate-400 ml-2">{inv.company_name}</span>
                    </div>
                    <ChangeBadge pct={inv.pct_change} />
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-3">
                    {inv.main_reason || 'Investigation processing...'}
                  </p>
                </div>

                <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center gap-1 text-emerald-400">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      {inv.confidence_level || inv.status}
                    </span>
                    <DataModeBadge mode={inv.data_mode} />
                  </div>
                  <button
                    onClick={() => navigate(`/investigations/${inv.id}`)}
                    className="font-semibold text-electric-cyan hover:underline"
                  >
                    View Report →
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
