import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink, Newspaper, RefreshCw } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, DataModeBadge } from '../components/ui/Badges';

export const NewsSentimentPage: React.FC = () => {
  const [symbol, setSymbol] = useState('');
  const [sector, setSector] = useState('');
  const [sentiment, setSentiment] = useState('');

  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['news-analytics', symbol, sector, sentiment],
    queryFn: () => api.getNews({ symbol, sector, sentiment }),
  });

  const { data: macroData } = useQuery({
    queryKey: ['macro-overview'],
    queryFn: api.getMacro,
  });

  const articles = data?.articles || [];
  const dist = Object.entries(data?.sentiment_distribution || {}).map(([name, count]) => ({
    name,
    count: Number(count),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Newspaper className="w-6 h-6 text-electric-cyan" /> Financial News & NLP Sentiment Analytics
          </h1>
          <p className="text-sm text-slate-400">
            Deduplicated news feeds, sentiment polarity scoring (-1 to +1), and direct publisher links
          </p>
        </div>
        <button
          onClick={() => api.getNews({ symbol: symbol || 'RELIANCE.NS', refresh: true }).then(() => refetch())}
          disabled={isFetching}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-electric-blue text-white text-sm font-semibold"
        >
          <RefreshCw className={`w-4 h-4 ${isFetching ? 'animate-spin' : ''}`} /> Fetch Fresh News
        </button>
      </div>

      {/* Filters */}
      <div className="terminal-card p-4 flex flex-wrap gap-3">
        <input
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          placeholder="Filter by ticker (e.g. RELIANCE.NS)"
          className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        />
        <select
          value={sector}
          onChange={(e) => setSector(e.target.value)}
          className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        >
          <option value="">All Sectors</option>
          <option value="Energy">Energy</option>
          <option value="Financial Services">Financial Services</option>
          <option value="Information Technology">Information Technology</option>
          <option value="Automobiles">Automobiles</option>
          <option value="Technology">Technology</option>
        </select>
        <select
          value={sentiment}
          onChange={(e) => setSentiment(e.target.value)}
          className="px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700"
        >
          <option value="">All Sentiments</option>
          <option value="Very Positive">Very Positive</option>
          <option value="Positive">Positive</option>
          <option value="Neutral">Neutral</option>
          <option value="Negative">Negative</option>
          <option value="Very Negative">Very Negative</option>
        </select>
      </div>

      {/* Sentiment Chart + Macro Context */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="terminal-card p-5 lg:col-span-2">
          <h2 className="text-base font-semibold mb-3">Sentiment Distribution</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dist}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f1629', borderColor: '#1c2847', borderRadius: 8 }} />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {dist.map((d, i) => (
                    <Cell
                      key={i}
                      fill={
                        d.name.includes('Positive') ? '#10b981' : d.name.includes('Negative') ? '#ef4444' : '#64748b'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="terminal-card p-5 space-y-3">
          <h2 className="text-base font-semibold">Macroeconomic Events</h2>
          <div className="space-y-2.5 max-h-60 overflow-y-auto">
            {(macroData?.events || []).map((ev: any) => (
              <div key={ev.id} className="p-2.5 rounded-lg bg-slate-50 dark:bg-navy-850 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{ev.title}</span>
                  {ev.is_demo_data && <DataModeBadge mode="demo" />}
                </div>
                <div className="text-electric-cyan font-mono">{ev.indicator_value}</div>
                <p className="text-slate-400">{ev.summary}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Articles Feed */}
      {isLoading ? (
        <CardSkeleton className="h-64" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {articles.map((art: any) => (
            <div key={art.id} className="terminal-card p-4 space-y-2.5">
              <div className="flex items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-electric-cyan">{art.related_symbol || 'MARKET'}</span>
                  <span className="text-slate-400">{art.publisher}</span>
                  {art.is_demo_data && <DataModeBadge mode="demo" />}
                </div>
                {art.sentiment && (
                  <span
                    className={`px-2 py-0.5 rounded font-semibold ${
                      art.sentiment.classification.includes('Positive')
                        ? 'bg-market-up/15 text-market-up'
                        : art.sentiment.classification.includes('Negative')
                        ? 'bg-market-down/15 text-market-down'
                        : 'bg-slate-500/15 text-slate-400'
                    }`}
                  >
                    {art.sentiment.classification} ({art.sentiment.score > 0 ? '+' : ''}{art.sentiment.score})
                  </span>
                )}
              </div>

              <a
                href={art.url}
                target="_blank"
                rel="noopener noreferrer"
                className="block text-sm font-semibold hover:text-electric-cyan transition-colors"
              >
                {art.headline} <ExternalLink className="w-3.5 h-3.5 inline ml-1" />
              </a>

              {art.sentiment && (
                <p className="text-xs text-slate-500 dark:text-slate-400">{art.sentiment.explanation}</p>
              )}

              <div className="text-[11px] text-slate-400 flex justify-between pt-1">
                <span>Category: {art.category}</span>
                <span>{new Date(art.published_at).toLocaleString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
