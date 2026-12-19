import React, { useEffect, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Sparkles, Search, TrendingUp, Cpu } from 'lucide-react';
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { useAppStore } from '../store/useAppStore';
import { CardSkeleton, ChangeBadge, DataModeBadge, formatLargeNum } from '../components/ui/Badges';

const PERIODS = ['intraday', '1D', '5D', '1M', '3M', '6M', '1Y', '5Y'];
const EXCHANGES = ['', 'NSE', 'BSE', 'NASDAQ', 'NYSE'];

export const StockAnalysisPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { selectedSymbol, setSelectedSymbol } = useAppStore();
  const initialSymbol = searchParams.get('symbol') || selectedSymbol || 'RELIANCE.NS';

  const [symbol, setSymbol] = useState(initialSymbol);
  const [searchText, setSearchText] = useState(initialSymbol);
  const [exchange, setExchange] = useState('');
  const [period, setPeriod] = useState('3M');
  const [showDropdown, setShowDropdown] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const paramSym = searchParams.get('symbol');
    if (paramSym && paramSym !== symbol) {
      setSymbol(paramSym);
      setSearchText(paramSym);
      setSelectedSymbol(paramSym);
    }
  }, [searchParams, symbol, setSelectedSymbol]);

  const { data: searchRes } = useQuery({
    queryKey: ['stock-search', searchText, exchange],
    queryFn: () => api.searchStocks(searchText, exchange),
  });

  const { data: detail, isLoading: detailLoading } = useQuery({
    queryKey: ['stock-detail', symbol],
    queryFn: () => api.getStock(symbol, true),
  });

  const benchmark = symbol.endsWith('.NS') || symbol.endsWith('.BO') ? '^NSEI' : '^GSPC';
  const { data: history, isLoading: histLoading } = useQuery({
    queryKey: ['stock-history', symbol, period, benchmark],
    queryFn: () => api.getStockHistory(symbol, period, benchmark),
  });

  const investigateMutation = useMutation({
    mutationFn: () => api.createInvestigation(symbol, period, false),
    onSuccess: (inv) => {
      navigate(`/investigations/${inv.id}`);
    },
  });

  const selectSymbol = (sym: string) => {
    setSymbol(sym);
    setSearchText(sym);
    setSelectedSymbol(sym);
    setSearchParams({ symbol: sym });
    setShowDropdown(false);
  };

  const bars = history?.bars || [];

  return (
    <div className="space-y-6">
      {/* Search & Controls Bar */}
      <div className="terminal-card p-4 flex flex-col lg:flex-row lg:items-center gap-3 justify-between">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[240px] max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={searchText}
              onFocus={() => setShowDropdown(true)}
              onChange={(e) => {
                setSearchText(e.target.value);
                setShowDropdown(true);
              }}
              placeholder="Search ticker or company name..."
              className="w-full pl-9 pr-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-electric-cyan"
            />
            {showDropdown && searchRes?.results?.length > 0 && (
              <div className="absolute left-0 right-0 mt-1 terminal-card shadow-2xl z-30 max-h-64 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800">
                {searchRes.results.map((item: any) => (
                  <button
                    key={item.symbol}
                    onClick={() => selectSymbol(item.symbol)}
                    className="w-full px-3 py-2 text-left hover:bg-slate-100 dark:hover:bg-navy-800 flex items-center justify-between text-xs"
                  >
                    <div>
                      <span className="font-bold">{item.symbol}</span>
                      <span className="text-slate-400 ml-2">{item.company_name}</span>
                    </div>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-navy-800 text-slate-300">{item.exchange}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <select
            value={exchange}
            onChange={(e) => setExchange(e.target.value)}
            className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
          >
            {EXCHANGES.map((ex) => (
              <option key={ex || 'ALL'} value={ex}>
                {ex || 'All Exchanges'}
              </option>
            ))}
          </select>

          <button
            onClick={() => selectSymbol(searchText.trim().toUpperCase())}
            className="px-4 py-2 rounded-lg bg-slate-200 dark:bg-navy-800 hover:bg-electric-blue hover:text-white text-sm font-medium transition-colors"
          >
            Analyze Stock
          </button>
        </div>

        <button
          onClick={() => investigateMutation.mutate()}
          disabled={investigateMutation.isPending}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-gradient-to-r from-electric-blue via-electric-cyan to-electric-violet text-white text-sm font-semibold shadow-lg shadow-electric-blue/25 hover:opacity-95 disabled:opacity-60"
        >
          <Sparkles className="w-4 h-4" />
          {investigateMutation.isPending ? 'Launching 10 AI Agents...' : 'Investigate Price Movement'}
        </button>
      </div>

      {/* Error Banner */}
      {investigateMutation.isError && (
        <div className="terminal-card p-3.5 border-rose-500/40 bg-rose-500/10 text-rose-400 text-sm">
          Failed to start AI investigation: {(investigateMutation.error as Error)?.message || 'Backend unavailable'}
        </div>
      )}

      {/* Company Overview */}
      {detailLoading ? (
        <CardSkeleton className="h-44" />
      ) : detail ? (
        <div className="terminal-card p-5 space-y-5">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h1 className="text-2xl font-bold">{detail.company_name}</h1>
                <span className="px-2 py-0.5 rounded text-xs font-mono bg-electric-blue/15 text-electric-cyan border border-electric-blue/30">
                  {detail.symbol} • {detail.exchange}
                </span>
                <DataModeBadge mode={detail.data_mode} />
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Sector: {detail.sector} • Industry: {detail.industry} • Source: {detail.data_source}
              </p>
            </div>
            <div className="text-left md:text-right">
              <div className="text-3xl font-bold font-mono tabular-nums">
                {detail.currency === 'INR' ? '₹' : '$'}
                {detail.current_price?.toLocaleString(undefined, { maximumFractionDigits: 2 })}
              </div>
              <div className="flex items-center md:justify-end gap-2 mt-1">
                <ChangeBadge pct={detail.pct_change} size="md" />
                <span className="text-xs font-mono text-slate-400">
                  Prev Close: {detail.previous_close?.toLocaleString()}
                </span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
            {[
              { label: 'Market Cap', val: formatLargeNum(detail.market_cap, detail.currency) },
              { label: 'Day High', val: detail.day_high?.toLocaleString() ?? 'N/A' },
              { label: 'Day Low', val: detail.day_low?.toLocaleString() ?? 'N/A' },
              { label: '52W High', val: detail.week_52_high?.toLocaleString() ?? 'N/A' },
              { label: '52W Low', val: detail.week_52_low?.toLocaleString() ?? 'N/A' },
              { label: 'Volume', val: detail.volume ? detail.volume.toLocaleString() : 'N/A' },
            ].map((m) => (
              <div key={m.label} className="p-2.5 rounded-lg bg-slate-50 dark:bg-navy-850">
                <div className="text-[11px] text-slate-400">{m.label}</div>
                <div className="text-sm font-mono font-semibold mt-0.5">{m.val}</div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {/* Price Chart & Period Selector */}
      <div className="terminal-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-4 h-4 text-electric-cyan" />
            <h2 className="text-base font-semibold">Price Action & Volume ({period})</h2>
            <DataModeBadge mode={history?.data_mode} />
          </div>
          <div className="flex flex-wrap gap-1">
            {PERIODS.map((p) => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                className={`px-2.5 py-1 rounded text-xs font-medium ${
                  period === p
                    ? 'bg-electric-blue text-white'
                    : 'bg-slate-100 dark:bg-navy-850 text-slate-400 hover:text-white'
                }`}
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        {histLoading ? (
          <CardSkeleton className="h-72" />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={bars}>
                  <defs>
                    <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} minTickGap={24} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                  <Area type="monotone" dataKey="close" stroke="#06b6d4" strokeWidth={2} fill="url(#priceFill)" name="Close Price" />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={bars}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} minTickGap={24} />
                  <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} unit="%" />
                  <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                  <Legend />
                  <Line type="monotone" dataKey="stock_return_pct" stroke="#3b82f6" dot={false} strokeWidth={2} name={`${symbol} %`} />
                  <Line type="monotone" dataKey="benchmark_return_pct" stroke="#8b5cf6" dot={false} strokeWidth={2} name={`${benchmark} %`} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        <div className="h-36 pt-2 border-t border-slate-200 dark:border-slate-800">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bars}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" />
              <XAxis dataKey="date" hide />
              <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} />
              <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
              <Bar dataKey="volume" fill="#3b82f6" opacity={0.65} name="Volume" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="terminal-card p-4 flex flex-col sm:flex-row items-center justify-between gap-3 bg-gradient-to-r from-electric-blue/10 to-electric-violet/10">
        <div className="flex items-center gap-3">
          <Cpu className="w-6 h-6 text-electric-cyan shrink-0" />
          <div className="text-sm">
            <strong>Need to know WHY {symbol} moved?</strong> Launch all 10 specialized AI agents (Fundamentals, News, Sentiment, Sector, Macro, Technicals, Institutional) via LangGraph.
          </div>
        </div>
        <button
          onClick={() => investigateMutation.mutate()}
          disabled={investigateMutation.isPending}
          className="px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold shrink-0"
        >
          Run AI Investigation
        </button>
      </div>
    </div>
  );
};
