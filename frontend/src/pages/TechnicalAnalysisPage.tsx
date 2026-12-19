import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart3 } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { useAppStore } from '../store/useAppStore';
import { CardSkeleton, DataModeBadge } from '../components/ui/Badges';

export const TechnicalAnalysisPage: React.FC = () => {
  const { selectedSymbol, setSelectedSymbol } = useAppStore();
  const [symbol, setSymbol] = useState(selectedSymbol || 'RELIANCE.NS');
  const [inputSym, setInputSym] = useState(selectedSymbol || 'RELIANCE.NS');

  const { data: tech, isLoading } = useQuery({
    queryKey: ['technical', symbol],
    queryFn: () => api.getStockTechnical(symbol, '6M'),
  });

  const { data: hist } = useQuery({
    queryKey: ['technical-hist', symbol],
    queryFn: () => api.getStockHistory(symbol, '6M', '^NSEI'),
  });

  const signals = tech?.signals || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-electric-cyan" /> Quantitative Technical Analysis
          </h1>
          <p className="text-sm text-slate-400">
            RSI, MACD, Moving Averages, Bollinger Bands, VWAP, ATR, Relative Volume & Volatility
          </p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (inputSym.trim()) {
              const s = inputSym.trim().toUpperCase();
              setSymbol(s);
              setSelectedSymbol(s);
            }
          }}
          className="flex gap-2"
        >
          <input
            value={inputSym}
            onChange={(e) => setInputSym(e.target.value)}
            className="px-3 py-2 rounded-lg text-sm bg-white dark:bg-navy-900 border border-slate-200 dark:border-slate-700"
          />
          <button type="submit" className="px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold">
            Compute Indicators
          </button>
        </form>
      </div>

      {isLoading ? (
        <CardSkeleton className="h-72" />
      ) : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3.5">
            {[
              ['RSI (14)', tech?.rsi_14],
              ['MACD', tech?.macd],
              ['MACD Signal', tech?.macd_signal],
              ['SMA 20', tech?.sma_20],
              ['SMA 50', tech?.sma_50],
              ['SMA 200', tech?.sma_200],
              ['EMA 20', tech?.ema_20],
              ['VWAP (20)', tech?.vwap],
              ['ATR (14)', tech?.atr_14],
              ['Rel Volume', tech?.relative_volume ? `${tech.relative_volume}x` : 'N/A'],
              ['Hist Vol %', tech?.historical_volatility ? `${tech.historical_volatility}%` : 'N/A'],
              ['Support / Res', `${tech?.support_level ?? '—'} / ${tech?.resistance_level ?? '—'}`],
            ].map(([label, val]) => (
              <div key={String(label)} className="terminal-card p-3">
                <div className="text-[11px] text-slate-400">{label}</div>
                <div className="text-sm font-mono font-bold mt-1">{val ?? 'N/A'}</div>
              </div>
            ))}
          </div>

          <div className="terminal-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold">{symbol} Price Trajectory (6M)</h2>
                <DataModeBadge mode={tech?.data_mode} />
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="px-2 py-0.5 rounded bg-electric-blue/15 text-electric-cyan">
                  Momentum: {signals.momentum_bias || 'Neutral'}
                </span>
                {signals.breakout && <span className="px-2 py-0.5 rounded bg-market-up/15 text-market-up">Breakout</span>}
                {signals.breakdown && <span className="px-2 py-0.5 rounded bg-market-down/15 text-market-down">Breakdown</span>}
                {signals.overbought && <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-400">Overbought</span>}
                {signals.oversold && <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400">Oversold</span>}
              </div>
            </div>

            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={hist?.bars || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#94a3b8' }} minTickGap={24} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                  <Line type="monotone" dataKey="close" stroke="#06b6d4" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="space-y-1.5 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-300">
              <div className="font-semibold text-electric-cyan">Technical Observations</div>
              {(tech?.observations || []).map((obs: string, idx: number) => (
                <div key={idx}>• {obs}</div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
