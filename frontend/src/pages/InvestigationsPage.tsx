import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  FileSearch,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, ChangeBadge, DataModeBadge, formatLargeNum } from '../components/ui/Badges';
import { InvestigationDetail } from '../types';

export const InvestigationsPage: React.FC = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [newSymbol, setNewSymbol] = useState('RELIANCE.NS');
  const [inspectAgent, setInspectAgent] = useState<string | null>(null);

  const { data: listData, isLoading: listLoading, isError: listIsError } = useQuery({
    queryKey: ['investigations'],
    queryFn: () => api.listInvestigations(),
  });

  const { data: detail, isLoading: detailLoading } = useQuery<InvestigationDetail>({
    queryKey: ['investigation', id],
    queryFn: () => api.getInvestigation(id!),
    enabled: Boolean(id),
    refetchInterval: (q) => (q.state.data?.status === 'running' || q.state.data?.status === 'pending' ? 1500 : false),
  });

  const createMutation = useMutation({
    mutationFn: () => api.createInvestigation(newSymbol.trim().toUpperCase(), '1D', false),
    onSuccess: (inv) => {
      queryClient.invalidateQueries({ queryKey: ['investigations'] });
      navigate(`/investigations/${inv.id}`);
    },
  });

  const refreshMutation = useMutation({
    mutationFn: () => api.refreshInvestigation(id!, false),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['investigation', id] });
    },
  });

  // If no ID selected, show launcher + investigations directory
  if (!id) {
    const items = listData?.investigations || [];
    return (
      <div className="space-y-6">
        <div className="terminal-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">AI Price Movement Investigations</h1>
            <p className="text-sm text-slate-400">Launch a 10-agent LangGraph investigation or inspect a completed report</p>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (newSymbol.trim()) createMutation.mutate();
            }}
            className="flex gap-2"
          >
            <input
              value={newSymbol}
              onChange={(e) => setNewSymbol(e.target.value)}
              placeholder="Ticker (e.g. RELIANCE.NS, INFY.NS)"
              className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
            />
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-electric-blue to-electric-violet text-white text-sm font-semibold"
            >
              <Sparkles className="w-4 h-4" />
              {createMutation.isPending ? 'Starting...' : 'Investigate'}
            </button>
          </form>
        </div>

        {createMutation.isError && (
          <div className="terminal-card p-4 border-rose-500/40 bg-rose-500/10 text-rose-400 text-sm">
            Failed to launch investigation: {(createMutation.error as Error)?.message || 'Server error'}
          </div>
        )}

        {listLoading ? (
          <CardSkeleton className="h-64" />
        ) : listIsError ? (
          <div className="terminal-card p-8 text-center space-y-2 border-rose-500/40 text-rose-400">
            <AlertCircle className="w-8 h-8 mx-auto" />
            <h3 className="text-base font-semibold">Unable to fetch investigations from backend API</h3>
          </div>
        ) : items.length === 0 ? (
          <div className="terminal-card p-10 text-center space-y-3">
            <FileSearch className="w-10 h-10 text-electric-cyan mx-auto" />
            <h3 className="text-lg font-semibold">No Investigations Yet</h3>
            <p className="text-sm text-slate-400">Enter a stock symbol above and click Investigate to generate your first AI report.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {items.map((inv: any) => (
              <div
                key={inv.id}
                onClick={() => navigate(`/investigations/${inv.id}`)}
                className="terminal-card-hover p-4 cursor-pointer space-y-2.5"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-bold">{inv.symbol}</span>
                    <span className="text-xs text-slate-400 ml-2">{inv.company_name}</span>
                  </div>
                  <ChangeBadge pct={inv.pct_change} />
                </div>
                <p className="text-xs text-slate-500 dark:text-slate-300 line-clamp-2">{inv.main_reason || 'Processing...'}</p>
                <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
                  <span>Scope: {inv.movement_scope || inv.status} • Confidence: {inv.confidence_level || '—'}</span>
                  <span className="text-electric-cyan font-semibold">Open Report →</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (detailLoading || !detail) {
    return (
      <div className="space-y-4">
        <CardSkeleton className="h-32" />
        <CardSkeleton className="h-64" />
      </div>
    );
  }

  const rp = detail.report_payload || {};
  const mon = rp.movement_summary || {};
  const factors = rp.primary_factors || detail.evidence_items || [];
  const fund = rp.fundamentals || {};
  const fundMetrics = fund.metrics || {};
  const newsSent = rp.news_and_sentiment || {};
  const sec = rp.sector_impact || {};
  const mkt = rp.overall_market_impact || {};
  const tech = rp.technical_analysis || {};
  const inst = rp.institutional_activity || {};
  const finalExp = rp.final_explanation || {};
  const scenarios = rp.future_scenarios || {};

  const sentDistData = Object.entries(newsSent.distribution || {}).map(([name, count]) => ({
    name,
    count: Number(count),
  }));

  return (
    <div className="space-y-6">
      {/* Report Header */}
      <div className="terminal-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-electric-blue/15 text-electric-cyan border border-electric-blue/30">
              Report #{detail.id}
            </span>
            <h1 className="text-2xl font-bold">{detail.company_name} ({detail.symbol})</h1>
            <ChangeBadge pct={detail.pct_change} size="md" />
            <DataModeBadge mode={detail.data_mode} />
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Period: {detail.period} • Trigger: {detail.trigger_type} • Scope: <strong>{detail.movement_scope || 'Evaluating'}</strong> • Confidence:{' '}
            <strong>{detail.confidence_level || detail.status}</strong> ({Math.round((detail.confidence_score || 0) * 100)}%)
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => refreshMutation.mutate()}
            disabled={refreshMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-sm font-medium hover:border-electric-cyan"
          >
            <RefreshCw className={`w-4 h-4 ${refreshMutation.isPending || detail.status === 'running' ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <a
            href={api.getPdfUrl(detail.id)}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold hover:bg-blue-600"
          >
            <Download className="w-4 h-4" /> Export PDF
          </a>
        </div>
      </div>

      {/* Live Agent Execution Strip while running or completed */}
      <div className="terminal-card p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
            Multi-Agent Execution Pipeline ({detail.status.toUpperCase()})
          </h2>
          <span className="text-xs text-slate-400">Click any agent to inspect raw JSON output</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
          {(detail.agent_executions || []).map((ag) => {
            const color =
              ag.status === 'Completed'
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-400'
                : ag.status === 'Running'
                ? 'border-electric-cyan/50 bg-electric-cyan/10 text-electric-cyan animate-pulse'
                : ag.status === 'Failed'
                ? 'border-rose-500/40 bg-rose-500/10 text-rose-400'
                : 'border-slate-700 bg-navy-850 text-slate-400';

            return (
              <button
                key={ag.agent_key}
                onClick={() => setInspectAgent(inspectAgent === ag.agent_key ? null : ag.agent_key)}
                className={`p-2.5 rounded-lg border text-left transition-all ${color}`}
              >
                <div className="flex items-center justify-between gap-1 text-xs font-semibold">
                  <span className="truncate">{ag.agent_name.replace(' Agent', '')}</span>
                  {ag.status === 'Completed' ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : <Clock className="w-3.5 h-3.5 shrink-0" />}
                </div>
                <div className="text-[10px] opacity-80 mt-1">
                  {ag.status} {ag.execution_time_ms ? `• ${Math.round(ag.execution_time_ms)}ms` : ''}
                </div>
              </button>
            );
          })}
        </div>

        {inspectAgent && (
          <div className="mt-4 p-3 rounded-lg bg-navy-950 border border-slate-800 text-xs font-mono overflow-x-auto max-h-64">
            <div className="flex items-center justify-between mb-2 text-electric-cyan">
              <span>Agent Inspector: {inspectAgent}</span>
              <button onClick={() => setInspectAgent(null)} className="text-slate-400 hover:text-white">Close</button>
            </div>
            <pre className="whitespace-pre-wrap text-slate-300">
              {JSON.stringify(detail.agent_reports?.find((r) => r.agent_key === inspectAgent) || {}, null, 2)}
            </pre>
          </div>
        )}
      </div>

      {detail.status === 'completed' && (
        <>
          {/* Section A & I: Movement Summary + Main AI Explanation */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="terminal-card p-5 space-y-3">
              <h2 className="text-base font-semibold text-electric-cyan">A. Movement Summary</h2>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-xs text-slate-400">Price Change</div>
                  <div className="font-mono font-bold">{mon.price_change ?? 'N/A'} ({detail.pct_change ?? 0}%)</div>
                </div>
                <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-xs text-slate-400">Volume Ratio</div>
                  <div className="font-mono font-bold">{mon.volume_ratio ?? 1}x Avg</div>
                </div>
                <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-xs text-slate-400">Benchmark</div>
                  <div className="font-mono font-bold">{detail.benchmark_pct_change ?? 0}%</div>
                </div>
                <div className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-xs text-slate-400">Classification</div>
                  <div className="font-semibold text-xs mt-0.5">{mon.movement_classification || 'Session Move'}</div>
                </div>
              </div>
            </div>

            <div className="terminal-card p-5 lg:col-span-2 space-y-3 border-electric-blue/30">
              <h2 className="text-base font-semibold text-electric-cyan">I. Final AI Explanation — "What caused this stock to move?"</h2>
              <p className="text-sm font-medium text-slate-900 dark:text-white">{finalExp.main_explanation || detail.main_reason}</p>
              <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">{finalExp.executive_summary || detail.executive_summary}</p>
              {finalExp.conflicting_evidence?.length > 0 && (
                <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs space-y-1">
                  <div className="font-semibold text-amber-400">Conflicting Signals Observed</div>
                  {finalExp.conflicting_evidence.map((c: string, i: number) => <div key={i}>• {c}</div>)}
                </div>
              )}
              {finalExp.missing_information?.length > 0 && (
                <div className="p-3 rounded-lg bg-slate-100 dark:bg-navy-850 text-xs text-slate-400 space-y-1">
                  <div className="font-semibold text-slate-300">Data Gaps & Freshness Notes</div>
                  {finalExp.missing_information.slice(0, 4).map((m: string, i: number) => <div key={i}>• {m}</div>)}
                </div>
              )}
            </div>
          </div>

          {/* Section B: Ranked Primary Factors */}
          <div className="terminal-card p-5 space-y-4">
            <h2 className="text-base font-semibold">B. Ranked Primary Contributing Factors & Evidence</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {factors.map((f: any, idx: number) => (
                <div key={idx} className="p-4 rounded-xl bg-slate-50 dark:bg-navy-850 border border-slate-200 dark:border-slate-800 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="text-sm font-semibold">
                      #{f.rank || idx + 1} {f.factor_title}
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold uppercase ${
                        f.impact_direction === 'Positive'
                          ? 'bg-market-up/15 text-market-up'
                          : f.impact_direction === 'Negative'
                          ? 'bg-market-down/15 text-market-down'
                          : 'bg-slate-500/15 text-slate-400'
                      }`}
                    >
                      {f.impact_direction}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{f.explanation}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] text-slate-400">
                    <span>
                      <strong className="text-electric-cyan">{f.fact_classification}</strong> • Strength: {f.evidence_strength} • Conf:{' '}
                      {Math.round((f.confidence_score || 0) * 100)}%
                    </span>
                    <span className="inline-flex items-center gap-1">
                      {f.source}
                      {f.source_url && (
                        <a href={f.source_url} target="_blank" rel="noopener noreferrer" className="text-electric-cyan">
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Sections C & D: Fundamentals + News Sentiment */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="terminal-card p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">C. Company Fundamentals</h2>
                <DataModeBadge mode={fund.data_mode} />
              </div>
              <p className="text-xs text-slate-400">{fund.fundamental_relevance_note}</p>
              <div className="grid grid-cols-3 gap-2.5 text-xs">
                {[
                  ['Revenue', formatLargeNum(fundMetrics.revenue)],
                  ['Net Profit', formatLargeNum(fundMetrics.net_profit)],
                  ['EBITDA', formatLargeNum(fundMetrics.ebitda)],
                  ['P/E Ratio', fundMetrics.pe_ratio != null ? Number(fundMetrics.pe_ratio).toFixed(2) : 'N/A'],
                  ['P/B Ratio', fundMetrics.pb_ratio != null ? Number(fundMetrics.pb_ratio).toFixed(2) : 'N/A'],
                  ['ROE %', fundMetrics.roe != null ? `${Number(fundMetrics.roe).toFixed(2)}%` : 'N/A'],
                  ['Debt/Equity', fundMetrics.debt_to_equity != null ? Number(fundMetrics.debt_to_equity).toFixed(2) : 'N/A'],
                  ['Op Margin', fundMetrics.operating_margin != null ? `${Number(fundMetrics.operating_margin).toFixed(2)}%` : 'N/A'],
                  ['Profit Margin', fundMetrics.profit_margin != null ? `${Number(fundMetrics.profit_margin).toFixed(2)}%` : 'N/A'],
                ].map(([k, v]) => (
                  <div key={String(k)} className="p-2.5 rounded bg-slate-50 dark:bg-navy-850">
                    <div className="text-slate-400">{k}</div>
                    <div className="font-mono font-semibold mt-0.5">{String(v)}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="terminal-card p-5 space-y-3">
              <h2 className="text-base font-semibold">D. News & Sentiment Distribution</h2>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={sentDistData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {sentDistData.map((d, i) => (
                        <Cell
                          key={i}
                          fill={
                            d.name.includes('Positive')
                              ? '#10b981'
                              : d.name.includes('Negative')
                              ? '#ef4444'
                              : '#64748b'
                          }
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-2 max-h-44 overflow-y-auto">
                {(newsSent.items || []).slice(0, 4).map((n: any, i: number) => (
                  <a
                    key={i}
                    href={n.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block p-2.5 rounded-lg bg-slate-50 dark:bg-navy-850 hover:border-electric-cyan/40 border border-transparent text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium line-clamp-1">{n.headline}</span>
                      <span className="shrink-0 font-mono text-[10px] px-1.5 py-0.5 rounded bg-navy-900 text-electric-cyan">
                        {n.classification} ({n.sentiment_score > 0 ? '+' : ''}{n.sentiment_score})
                      </span>
                    </div>
                  </a>
                ))}
              </div>
            </div>
          </div>

          {/* Sections E, F, G, H */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="terminal-card p-5 space-y-3">
              <h2 className="text-base font-semibold">E & F. Sector & Overall Market Impact</h2>
              <div className="text-xs text-slate-300 space-y-1">
                <div>
                  Sector: <strong>{sec.sector_name}</strong> ({sec.sector_change_pct > 0 ? '+' : ''}{sec.sector_change_pct}%) •{' '}
                  Driver: <strong className="text-electric-cyan">{sec.driver_classification}</strong>
                </div>
                <div>
                  Broad Benchmark ({mkt.primary_benchmark}): <strong>{mkt.benchmark_change_pct > 0 ? '+' : ''}{mkt.benchmark_change_pct}%</strong> •{' '}
                  Stock Alpha: <strong>{mkt.stock_vs_benchmark_alpha_pct > 0 ? '+' : ''}{mkt.stock_vs_benchmark_alpha_pct}%</strong>
                </div>
              </div>
              {sec.peers?.length > 0 && (
                <div className="grid grid-cols-2 gap-2 pt-2">
                  {sec.peers.map((p: any) => (
                    <div key={p.symbol} className="p-2 rounded bg-slate-50 dark:bg-navy-850 flex items-center justify-between text-xs">
                      <span className="font-semibold">{p.symbol}</span>
                      <ChangeBadge pct={p.pct_change} />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="terminal-card p-5 space-y-3">
              <h2 className="text-base font-semibold">G & H. Technicals & Institutional Disclosures</h2>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-slate-400">RSI (14)</div>
                  <div className="font-mono font-semibold">{tech.rsi_14 != null ? Number(tech.rsi_14).toFixed(2) : 'N/A'}</div>
                </div>
                <div className="p-2 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-slate-400">SMA 20 / 50</div>
                  <div className="font-mono font-semibold">
                    {tech.sma_20 != null ? Number(tech.sma_20).toFixed(2) : '—'} / {tech.sma_50 != null ? Number(tech.sma_50).toFixed(2) : '—'}
                  </div>
                </div>
                <div className="p-2 rounded bg-slate-50 dark:bg-navy-850">
                  <div className="text-slate-400">Support / Res</div>
                  <div className="font-mono font-semibold">
                    {tech.support_level != null ? Number(tech.support_level).toFixed(2) : '—'} / {tech.resistance_level != null ? Number(tech.resistance_level).toFixed(2) : '—'}
                  </div>
                </div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-navy-850 text-xs space-y-1">
                <div className="font-semibold text-electric-cyan">
                  Institutional Ownership ({inst.data_frequency || 'Quarterly'} — Reported: {inst.reporting_date || 'N/A'})
                </div>
                <div>
                  Institutions: {inst.institutional_ownership_pct ?? 'N/A'}% • Promoter/Insider:{' '}
                  {inst.promoter_or_insider_pct ?? inst.promoter_holding_pct ?? 'N/A'}%
                </div>
                <div className="text-[11px] text-slate-400">{inst.note}</div>
              </div>
            </div>
          </div>

          {/* Section J: Future Scenarios + Disclaimer */}
          <div className="terminal-card p-5 space-y-4">
            <h2 className="text-base font-semibold">J. Future Scenarios & Monitoring Watchpoints</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {(['bullish', 'neutral', 'bearish'] as const).map((key) => {
                const sc = scenarios[key];
                if (!sc) return null;
                const border =
                  key === 'bullish'
                    ? 'border-market-up/40 bg-market-up/5'
                    : key === 'bearish'
                    ? 'border-market-down/40 bg-market-down/5'
                    : 'border-slate-600/40 bg-slate-500/5';
                return (
                  <div key={key} className={`p-4 rounded-xl border ${border} space-y-2 text-xs`}>
                    <div className="text-sm font-bold">{sc.title}</div>
                    <div>
                      <div className="font-semibold text-slate-400 uppercase text-[10px]">Conditions</div>
                      {(sc.conditions || []).map((c: string, i: number) => <div key={i}>• {c}</div>)}
                    </div>
                    <div>
                      <div className="font-semibold text-slate-400 uppercase text-[10px]">Key Risks</div>
                      {(sc.risks || []).map((r: string, i: number) => <div key={i}>• {r}</div>)}
                    </div>
                    <div>
                      <div className="font-semibold text-slate-400 uppercase text-[10px]">What to Monitor</div>
                      <div>{(sc.monitor || []).join(' • ')}</div>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="p-3 rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-800 flex items-start gap-2.5 text-xs text-slate-400">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{rp.disclaimer}</span>
            </div>
          </div>
        </>
      )}

      {detail.status === 'failed' && (
        <div className="terminal-card p-6 flex items-center gap-3 text-rose-400">
          <AlertCircle className="w-5 h-5" />
          <span>{detail.executive_summary || 'Investigation failed.'}</span>
        </div>
      )}
    </div>
  );
};
