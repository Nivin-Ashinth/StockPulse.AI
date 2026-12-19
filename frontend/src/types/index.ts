export interface MarketIndex {
  symbol: string;
  name: string;
  region: string;
  value: number;
  previous_close: number;
  change: number;
  change_pct: number;
  data_mode: string;
  source: string;
  last_updated: string | null;
}

export interface StockSummary {
  symbol: string;
  company_name: string;
  exchange: string;
  sector: string;
  industry: string;
  currency?: string;
  current_price: number;
  previous_close?: number;
  change?: number;
  pct_change: number;
  volume?: number;
  avg_volume?: number;
  volume_ratio?: number;
  market_cap?: number | null;
  data_mode: string;
  data_source?: string;
  last_updated?: string | null;
}

export interface InvestigationSummary {
  id: number;
  symbol: string;
  company_name: string;
  period: string;
  trigger_type: string;
  status: string;
  data_mode: string;
  price_at_investigation: number | null;
  previous_close: number | null;
  pct_change: number | null;
  volume_change_pct: number | null;
  benchmark_pct_change: number | null;
  movement_scope: string | null;
  confidence_level: string | null;
  confidence_score: number | null;
  main_reason: string | null;
  executive_summary: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface AgentExecutionItem {
  agent_key: string;
  agent_name: string;
  status: 'Pending' | 'Running' | 'Completed' | 'Failed';
  attempts: number;
  execution_time_ms: number | null;
  summary: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface InvestigationDetail extends InvestigationSummary {
  report_payload: any;
  agent_executions: AgentExecutionItem[];
  agent_reports: Array<{
    agent_key: string;
    agent_name: string;
    status: string;
    confidence_score: number;
    data_freshness: string;
    payload: any;
  }>;
  evidence_items: Array<{
    rank: number;
    factor_title: string;
    explanation: string;
    impact_direction: string;
    evidence_strength: string;
    fact_classification: string;
    source: string;
    source_url?: string | null;
    published_at?: string | null;
    confidence_score: number;
  }>;
}

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: string;
  theme_preference: 'dark' | 'light';
  default_exchange: string;
  movement_threshold_pct: number;
  volume_multiplier_threshold: number;
}
