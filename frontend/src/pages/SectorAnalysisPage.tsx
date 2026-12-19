import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { PieChart } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, ChangeBadge, DataModeBadge } from '../components/ui/Badges';

export const SectorAnalysisPage: React.FC = () => {
  const [selectedSector, setSelectedSector] = useState('Energy');
  const navigate = useNavigate();

  const { data: sectorsData, isLoading } = useQuery({
    queryKey: ['sectors'],
    queryFn: api.listSectors,
  });

  const { data: sectorPerf } = useQuery({
    queryKey: ['sector-perf', selectedSector],
    queryFn: () => api.getSectorPerformance(selectedSector),
    enabled: Boolean(selectedSector),
  });

  const sectors = sectorsData?.sectors || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <PieChart className="w-6 h-6 text-electric-cyan" /> Sector Rotation & Peer Comparison
        </h1>
        <p className="text-sm text-slate-400">
          Distinguish company-specific price action from sector-wide tailwinds and headwinds
        </p>
      </div>

      {isLoading ? (
        <CardSkeleton className="h-64" />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="terminal-card p-5 lg:col-span-2">
            <h2 className="text-base font-semibold mb-4">Sector Daily Performance (%)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sectors} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis type="number" unit="%" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <YAxis dataKey="name" type="category" width={145} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                  <Bar dataKey="day_change_pct" radius={[0, 6, 6, 0]}>
                    {sectors.map((s: any, i: number) => (
                      <Cell key={i} fill={s.day_change_pct >= 0 ? '#10b981' : '#ef4444'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="terminal-card p-5 space-y-2.5">
            <h2 className="text-base font-semibold mb-2">Select Sector</h2>
            {sectors.map((s: any) => (
              <button
                key={s.name}
                onClick={() => setSelectedSector(s.name)}
                className={`w-full p-3 rounded-lg border text-left flex items-center justify-between transition-colors ${
                  selectedSector === s.name
                    ? 'border-electric-cyan bg-electric-cyan/10'
                    : 'border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-850'
                }`}
              >
                <div>
                  <div className="text-sm font-semibold">{s.name}</div>
                  <div className="text-[11px] text-slate-400">{s.benchmark_index} • {s.stock_count} stocks</div>
                </div>
                <ChangeBadge pct={s.day_change_pct} />
              </button>
            ))}
          </div>
        </div>
      )}

      {sectorPerf && (
        <div className="terminal-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold">{sectorPerf.sector} Constituents</h2>
              <p className="text-xs text-slate-400">{sectorPerf.description}</p>
            </div>
            <span className="text-xs font-mono text-electric-cyan">Benchmark: {sectorPerf.benchmark_index}</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
            {(sectorPerf.peers || []).map((p: any) => (
              <div
                key={p.symbol}
                onClick={() => navigate(`/stock-analysis?symbol=${encodeURIComponent(p.symbol)}`)}
                className="p-3.5 rounded-xl bg-slate-50 dark:bg-navy-850 hover:border-electric-cyan/40 border border-slate-200 dark:border-slate-800 cursor-pointer flex items-center justify-between"
              >
                <div>
                  <div className="font-bold text-sm flex items-center gap-2">
                    {p.symbol} <DataModeBadge mode={p.data_mode} />
                  </div>
                  <div className="text-xs text-slate-400">{p.company_name}</div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-sm font-semibold">{p.current_price?.toLocaleString()}</div>
                  <ChangeBadge pct={p.pct_change} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
