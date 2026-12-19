import React, { useState } from 'react';
import { Bot, Send, Sparkles, X, ExternalLink } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { api } from '../services/api';
import { useNavigate } from 'react-router-dom';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  citations?: Array<{ label: string; source: string; url?: string; investigation_id?: number }>;
  disclaimer?: string;
}

const SUGGESTIONS = [
  'Why did Reliance increase today?',
  'Compare HDFC Bank with ICICI Bank',
  'Why is Tata Motors falling?',
  'Summarize today\'s major market developments',
];

export const ChatAssistantDrawer: React.FC = () => {
  const { chatOpen, setChatOpen } = useAppStore();
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: 'Hello! I am StockPulse AI Research Assistant. Ask me about stock price moves, fundamentals, news catalysts, peer comparisons, or completed multi-agent investigations.',
    },
  ]);
  const navigate = useNavigate();

  const sendQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setLoading(true);
    try {
      const res = await api.askChat(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          citations: res.citations,
          disclaimer: res.disclaimer,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Error querying financial knowledge base: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (!chatOpen) return null;

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-full max-w-md border-l border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 shadow-2xl flex flex-col">
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800 bg-gradient-to-r from-electric-blue/10 via-electric-cyan/10 to-electric-violet/10">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-electric-blue/20 text-electric-cyan">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold">StockPulse AI Research Copilot</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">Evidence-grounded • Source-cited</p>
          </div>
        </div>
        <button
          onClick={() => setChatOpen(false)}
          className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-navy-800 text-slate-400"
          aria-label="Close AI Assistant"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((m, idx) => (
          <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[90%] rounded-xl px-3.5 py-2.5 text-sm whitespace-pre-wrap ${
                m.role === 'user'
                  ? 'bg-electric-blue text-white'
                  : 'bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-200'
              }`}
            >
              <div className="space-y-1">
                {m.text.split('\n').map((line, li) => {
                  const heading = line.match(/^\*\*(.+)\*\*$/);
                  if (heading) {
                    return (
                      <div key={li} className="font-semibold text-electric-cyan text-xs uppercase tracking-wider pt-1">
                        {heading[1]}
                      </div>
                    );
                  }
                  return <div key={li}>{line}</div>;
                })}
              </div>
              {m.citations && m.citations.length > 0 && (
                <div className="mt-2.5 pt-2 border-t border-slate-200 dark:border-slate-700/60 space-y-1">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Sources</div>
                  <div className="flex flex-wrap gap-1.5">
                    {m.citations.map((c, ci) => (
                      <button
                        key={ci}
                        onClick={() => {
                          if (c.investigation_id) {
                            navigate(`/investigations/${c.investigation_id}`);
                            setChatOpen(false);
                          } else if (c.url) {
                            window.open(c.url, '_blank', 'noopener,noreferrer');
                          }
                        }}
                        className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded bg-navy-950/10 dark:bg-navy-950/60 hover:text-electric-cyan transition-colors"
                      >
                        <span>{c.label}</span>
                        {(c.url || c.investigation_id) && <ExternalLink className="w-3 h-3" />}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {m.disclaimer && (
                <p className="mt-1.5 text-[10px] text-slate-400 italic">{m.disclaimer}</p>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="text-xs text-electric-cyan flex items-center gap-2 animate-pulse">
            <Sparkles className="w-4 h-4" /> Retrieving database & investigation evidence...
          </div>
        )}
      </div>

      <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2.5">
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => sendQuestion(s)}
              className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 dark:bg-navy-800 hover:bg-electric-blue/20 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700 transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask why a stock moved or compare peers..."
            className="flex-1 px-3 py-2 rounded-lg text-sm bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-electric-blue"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-3.5 py-2 rounded-lg bg-electric-blue hover:bg-blue-600 disabled:opacity-50 text-white flex items-center justify-center"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
};
