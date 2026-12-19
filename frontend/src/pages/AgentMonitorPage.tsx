import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, Clock, Cpu, Loader2, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { CardSkeleton } from '../components/ui/Badges';

export const AgentMonitorPage: React.FC = () => {
  const [selectedInvId, setSelectedInvId] = useState<number | undefined>(undefined);

  const { data: invList } = useQuery({
    queryKey: ['investigations'],
    queryFn: () => api.listInvestigations(),
  });

  const { data, isLoading, isError } = useQuery({
    queryKey: ['agent-status', selectedInvId],
    queryFn: () => api.getAgentStatus(selectedInvId),
    refetchInterval: 2500,
  });

  const agents = data?.agents || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Cpu className="w-6 h-6 text-electric-cyan" /> Multi-Agent Execution Monitor
          </h1>
          <p className="text-sm text-slate-400">
            Live LangGraph orchestrator telemetry across all 10 specialized financial intelligence agents
          </p>
        </div>

        <select
          value={selectedInvId ?? ''}
          onChange={(e) => setSelectedInvId(e.target.value ? Number(e.target.value) : undefined)}
          className="px-3 py-2 rounded-lg text-sm bg-white dark:bg-navy-900 border border-slate-200 dark:border-slate-700"
        >
          <option value="">Latest Investigation</option>
          {(invList?.investigations || []).map((inv: any) => (
            <option key={inv.id} value={inv.id}>
              #{inv.id} — {inv.symbol} ({inv.status})
            </option>
          ))}
        </select>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {Array.from({ length: 6 }).map((_, i) => <CardSkeleton key={i} className="h-28" />)}
        </div>
      ) : isError ? (
        <div className="terminal-card p-6 border-rose-500/40 text-rose-400 text-sm">
          Unable to load agent execution telemetry from backend API.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {agents.map((ag: any) => {
            const icon =
              ag.status === 'Completed' ? (
                <CheckCircle2 className="w-5 h-5 text-market-up" />
              ) : ag.status === 'Running' ? (
                <Loader2 className="w-5 h-5 text-electric-cyan animate-spin" />
              ) : ag.status === 'Failed' ? (
                <XCircle className="w-5 h-5 text-market-down" />
              ) : (
                <Clock className="w-5 h-5 text-slate-400" />
              );

            return (
              <div key={ag.agent_key} className="terminal-card p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    {icon}
                    <div>
                      <div className="font-semibold text-sm">{ag.agent_name}</div>
                      <div className="text-[11px] font-mono text-slate-400">{ag.agent_key}</div>
                    </div>
                  </div>
                  <div className="text-right">
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 dark:bg-navy-850">
                      {ag.status}
                    </span>
                    {ag.execution_time_ms != null && (
                      <div className="text-[11px] font-mono text-slate-400 mt-0.5">
                        {Math.round(ag.execution_time_ms)} ms • tries: {ag.attempts}
                      </div>
                    )}
                  </div>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  {ag.summary || ag.error_message || 'Waiting for orchestrator dispatch...'}
                </p>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
