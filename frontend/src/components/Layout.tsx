import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Cpu,
  FileSearch,
  History,
  LayoutDashboard,
  LineChart,
  Menu,
  Moon,
  Newspaper,
  PieChart,
  Radar,
  Search,
  Settings,
  Star,
  Sun,
  X,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../services/api';
import { useAppStore } from '../store/useAppStore';
import { ChatAssistantDrawer } from './ChatAssistantDrawer';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/market-watch', label: 'Market Watch', icon: Radar },
  { to: '/stock-analysis', label: 'Stock Analysis', icon: LineChart },
  { to: '/investigations', label: 'AI Investigations', icon: FileSearch },
  { to: '/news-sentiment', label: 'News & Sentiment', icon: Newspaper },
  { to: '/sector-analysis', label: 'Sector Analysis', icon: PieChart },
  { to: '/technical-analysis', label: 'Technical Analysis', icon: BarChart3 },
  { to: '/agent-monitor', label: 'Agent Monitor', icon: Cpu },
  { to: '/watchlist', label: 'Watchlist', icon: Star },
  { to: '/historical-reports', label: 'Historical Reports', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC = () => {
  const { theme, toggleTheme, user, setChatOpen, liveConnected, setLiveConnected, setLastWsEvent, setSelectedSymbol } =
    useAppStore();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState('');
  const navigate = useNavigate();

  const { data: notifData, refetch: refetchNotifs } = useQuery({
    queryKey: ['notifications'],
    queryFn: api.getNotifications,
    refetchInterval: 20000,
  });

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const wsUrl = import.meta.env.VITE_WS_BASE_URL || `${proto}://${window.location.host}/ws/live`;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setLiveConnected(true);
      ws.onclose = () => setLiveConnected(false);
      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data);
          setLastWsEvent({ event: parsed.event, data: parsed.data, ts: new Date().toISOString() });
          if (parsed.event === 'investigation_completed' || parsed.event === 'movement_scan') {
            refetchNotifs();
          }
        } catch {
          // ignore
        }
      };
    } catch {
      setLiveConnected(false);
    }
    return () => {
      ws?.close();
    };
  }, [setLiveConnected, setLastWsEvent, refetchNotifs]);

  const notifications = notifData?.notifications || [];
  const unreadCount = notifications.filter((n: any) => !n.is_read).length;

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-navy-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-xs md:hidden"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform transition-transform duration-200 md:static md:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        } bg-white dark:bg-navy-900 border-r border-slate-200 dark:border-slate-800/80 flex flex-col shrink-0`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800/80">
          <div className="flex items-center gap-2.5 cursor-pointer" onClick={() => navigate('/')}>
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-electric-blue via-electric-cyan to-electric-violet flex items-center justify-center shadow-lg shadow-electric-blue/25">
              <Activity className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight">StockPulse AI</div>
              <div className="text-[10px] uppercase tracking-widest text-electric-cyan font-semibold">
                Multi-Agent Terminal
              </div>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="md:hidden text-slate-400">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-electric-blue/15 to-electric-cyan/10 text-electric-blue dark:text-electric-cyan border border-electric-blue/30'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-navy-800 hover:text-slate-900 dark:hover:text-slate-100'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800/80">
          <button
            onClick={() => setChatOpen(true)}
            className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg bg-gradient-to-r from-electric-blue to-electric-violet text-white text-sm font-semibold shadow-md shadow-electric-blue/20 hover:opacity-95 transition-opacity"
          >
            <Bot className="w-4 h-4" />
            Ask StockPulse AI
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 lg:px-6 border-b border-slate-200 dark:border-slate-800/80 bg-white/80 dark:bg-navy-900/80 backdrop-blur-md flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 flex-1">
            <button
              onClick={() => setSidebarOpen(true)}
              className="md:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-navy-800"
            >
              <Menu className="w-5 h-5" />
            </button>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (quickSearch.trim()) {
                  setSelectedSymbol(quickSearch.trim().toUpperCase());
                  navigate(`/stock-analysis?symbol=${encodeURIComponent(quickSearch.trim().toUpperCase())}`);
                  setQuickSearch('');
                }
              }}
              className="relative max-w-md w-full"
            >
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Jump to ticker (e.g. RELIANCE.NS, INFY.NS, NVDA)..."
                className="w-full pl-9 pr-4 py-1.5 text-sm rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700/80 focus:outline-none focus:border-electric-cyan"
              />
            </form>
          </div>

          <div className="flex items-center gap-2.5">
            <div
              className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs border border-slate-200 dark:border-slate-700/80 bg-slate-50 dark:bg-navy-850"
              title="WebSocket stream status"
            >
              <span className={`w-2 h-2 rounded-full ${liveConnected ? 'bg-market-up animate-pulse' : 'bg-amber-400'}`} />
              <span className="text-slate-500 dark:text-slate-300">{liveConnected ? 'WS Live' : 'Polling'}</span>
            </div>

            <div className="relative">
              <button
                onClick={() => setNotifOpen(!notifOpen)}
                className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-navy-800 relative"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-electric-cyan" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 terminal-card p-3 shadow-xl z-50 max-h-96 overflow-y-auto">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Alerts & Signals</span>
                    <button onClick={() => setNotifOpen(false)} className="text-xs text-slate-400 hover:text-white">
                      Close
                    </button>
                  </div>
                  <div className="space-y-2">
                    {notifications.slice(0, 6).map((n: any) => (
                      <div
                        key={n.id}
                        onClick={() => {
                          api.markNotificationRead(n.id);
                          if (n.investigation_id) navigate(`/investigations/${n.investigation_id}`);
                          setNotifOpen(false);
                        }}
                        className="p-2 rounded-lg bg-slate-50 dark:bg-navy-850 hover:border-electric-blue/40 border border-transparent cursor-pointer"
                      >
                        <div className="text-xs font-semibold">{n.title}</div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-2">{n.message}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-navy-800"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-700" />}
            </button>

            <button
              onClick={() => navigate('/settings')}
              className="hidden md:flex items-center gap-2 px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-navy-850 border border-slate-200 dark:border-slate-700/80 text-xs font-medium"
            >
              <span className="w-2 h-2 rounded-full bg-electric-cyan" />
              <span>{user ? user.full_name.split(' ')[0] : 'Analyst Mode'}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>

      <ChatAssistantDrawer />
    </div>
  );
};
