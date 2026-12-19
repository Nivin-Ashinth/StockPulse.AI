import React from 'react';
import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react';

export const DataModeBadge: React.FC<{ mode?: string | null }> = ({ mode }) => {
  const m = (mode || 'delayed').toLowerCase();
  const cls =
    m === 'live'
      ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30'
      : m === 'delayed' || m === 'historical'
      ? 'bg-amber-500/15 text-amber-400 border-amber-500/30'
      : 'bg-violet-500/15 text-violet-400 border-violet-500/30';

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider border ${cls}`}>
      {m}
    </span>
  );
};

export const ChangeBadge: React.FC<{ pct: number | null | undefined; size?: 'sm' | 'md' }> = ({ pct, size = 'sm' }) => {
  const val = pct ?? 0;
  const up = val > 0;
  const down = val < 0;
  const color = up
    ? 'text-market-up bg-market-up/15 border-market-up/30'
    : down
    ? 'text-market-down bg-market-down/15 border-market-down/30'
    : 'text-slate-400 bg-slate-500/15 border-slate-500/30';

  return (
    <span
      className={`inline-flex items-center gap-0.5 font-mono tabular-nums font-semibold rounded border ${color} ${
        size === 'md' ? 'px-2.5 py-1 text-sm' : 'px-1.5 py-0.5 text-xs'
      }`}
    >
      {up ? <ArrowUpRight className="w-3.5 h-3.5" /> : down ? <ArrowDownRight className="w-3.5 h-3.5" /> : <Minus className="w-3.5 h-3.5" />}
      {val > 0 ? `+${val.toFixed(2)}%` : `${val.toFixed(2)}%`}
    </span>
  );
};

export const CardSkeleton: React.FC<{ className?: string }> = ({ className = 'h-32' }) => (
  <div className={`terminal-card animate-pulse bg-slate-200/40 dark:bg-navy-800/50 ${className}`} />
);

export const formatLargeNum = (val: number | null | undefined, currency = 'INR') => {
  if (val === null || val === undefined) return 'N/A';
  const sym = currency === 'INR' ? '₹' : '$';
  if (Math.abs(val) >= 1e12) return `${sym}${(val / 1e12).toFixed(2)}T`;
  if (Math.abs(val) >= 1e9) return `${sym}${(val / 1e9).toFixed(2)}B`;
  if (Math.abs(val) >= 1e7 && currency === 'INR') return `${sym}${(val / 1e7).toFixed(2)}Cr`;
  if (Math.abs(val) >= 1e6) return `${sym}${(val / 1e6).toFixed(2)}M`;
  return `${sym}${val.toLocaleString()}`;
};
