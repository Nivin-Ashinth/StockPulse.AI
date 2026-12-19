import React, { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Download, GitCompare, History } from 'lucide-react';
import { api } from '../services/api';
import { CardSkeleton, ChangeBadge, DataModeBadge } from '../components/ui/Badges';

export const HistoricalReportsPage: React.FC = () => {
  const [symbolFilter, setSymbolFilter] = useState('');
  const [direction, setDirection] = useState('');
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const navigate = useNavigate();

  const { data, isLoading } = useQuery({
    queryKey: ['historical-investigations', symbolFilter, direction],
    queryFn: () => api.listInvestigations(symbolFilter, direction),
  });

  const compareMutation = useMutation({
    mutationFn: () => api.compareInvestigations(selectedIds),
  });

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev.slice(-4), id]));
  };

  const rows = data?.investigations || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <History className="w-6 h-6 text-electric-cyan" /> Historical Investigations & Comparison
          </h1>
          <p className="text-sm text-slate-400">
            Search stored investigation reports, export PDF briefs, or compare 2–5 reports side by side
          </p>
        </div>

        <button
          onClick={() => compareMutation.mutate()}
          disabled={selectedIds.length < 2 || compareMutation.isPending}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-electric-violet text-white text-sm font-semibold disabled:opacity-50"
        >
          <GitCompare className="w-4 h-4" /> Compare Selected ({selectedIds.length})
        </button>
      </div>

      <div className="terminal-card p-4 flex flex-wrap gap-3">
        <input
          value={symbolFilter}
          onChange={(e) => setSymbolFilter(e.target.value)}
          placeholder="Search symbol..."
          className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        />
        <select
          value={direction}
          onChange={(e) => setDirection(e.target.value)}
          className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        >
          <option value="">All Directions</option>
          <option value="up">Upward Moves</option>
          <option value="down">Downward Moves</option>
        </select>
      </div>

      {compareMutation.data && (
        <div className="terminal-card p-5 border-electric-violet/40 space-y-3">
          <div className="text-sm font-semibold text-electric-violet">Side-by-Side Comparison Summary</div>
          <p className="text-xs text-slate-300">{compareMutation.data.summary}</p>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {compareMutation.data.items.map((item: any) => (
              <div key={item.id} className="p-3 rounded-lg bg-navy-850 text-xs space-y-1.5">
                <div className="flex justify-between font-bold">
                  <span>#{item.id} {item.symbol}</span>
                  <ChangeBadge pct={item.pct_change} />
                </div>
                <div className="text-slate-400">Scope: {item.movement_scope} • Confidence: {item.confidence_level}</div>
                <div className="text-slate-300">{item.main_reason}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {isLoading ? (
        <CardSkeleton className="h-64" />
      ) : (
        <div className="terminal-card p-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase">
              <tr>
                <th className="py-2.5 px-2">Compare</th>
                <th className="py-2.5 px-2">ID</th>
                <th className="py-2.5 px-2">Symbol</th>
                <th className="py-2.5 px-2">Move</th>
                <th className="py-2.5 px-2">Scope</th>
                <th className="py-2.5 px-2">Main Finding</th>
                <th className="py-2.5 px-2">Mode</th>
                <th className="py-2.5 px-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/60 dark:divide-slate-800/60">
              {rows.map((r: any) => (
                <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-navy-850/60">
                  <td className="py-2.5 px-2">
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(r.id)}
                      onChange={() => toggleSelect(r.id)}
                    />
                  </td>
                  <td className="py-2.5 px-2 font-mono">#{r.id}</td>
                  <td className="py-2.5 px-2 font-bold">{r.symbol}</td>
                  <td className="py-2.5 px-2"><ChangeBadge pct={r.pct_change} /></td>
                  <td className="py-2.5 px-2">{r.movement_scope || r.status}</td>
                  <td className="py-2.5 px-2 max-w-md truncate">{r.main_reason || '—'}</td>
                  <td className="py-2.5 px-2"><DataModeBadge mode={r.data_mode} /></td>
                  <td className="py-2.5 px-2 text-right space-x-3">
                    <button onClick={() => navigate(`/investigations/${r.id}`)} className="text-electric-cyan hover:underline">
                      Open
                    </button>
                    <a href={api.getPdfUrl(r.id)} target="_blank" rel="noopener noreferrer" className="text-slate-400 hover:text-white inline-flex items-center gap-1">
                      <Download className="w-3 h-3" /> PDF
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
