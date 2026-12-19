import { create } from 'zustand';
import { UserProfile } from '../types';

interface AppState {
  theme: 'dark' | 'light';
  token: string | null;
  user: UserProfile | null;
  selectedSymbol: string;
  chatOpen: boolean;
  liveConnected: boolean;
  lastWsEvent: { event: string; data: any; ts: string } | null;
  setTheme: (theme: 'dark' | 'light') => void;
  toggleTheme: () => void;
  setAuth: (token: string | null, user: UserProfile | null) => void;
  setSelectedSymbol: (symbol: string) => void;
  setChatOpen: (open: boolean) => void;
  setLiveConnected: (connected: boolean) => void;
  setLastWsEvent: (evt: { event: string; data: any; ts: string } | null) => void;
}

const savedTheme = (localStorage.getItem('sp_theme') as 'dark' | 'light') || 'dark';
if (savedTheme === 'dark') {
  document.documentElement.classList.add('dark');
} else {
  document.documentElement.classList.remove('dark');
}

export const useAppStore = create<AppState>((set) => ({
  theme: savedTheme,
  token: localStorage.getItem('sp_token'),
  user: (() => {
    try {
      const raw = localStorage.getItem('sp_user');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  })(),
  selectedSymbol: 'RELIANCE.NS',
  chatOpen: false,
  liveConnected: false,
  lastWsEvent: null,
  setTheme: (theme) => {
    localStorage.setItem('sp_theme', theme);
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
    set({ theme });
  },
  toggleTheme: () =>
    set((state) => {
      const next = state.theme === 'dark' ? 'light' : 'dark';
      localStorage.setItem('sp_theme', next);
      if (next === 'dark') {
        document.documentElement.classList.add('dark');
      } else {
        document.documentElement.classList.remove('dark');
      }
      return { theme: next };
    }),
  setAuth: (token, user) => {
    if (token) localStorage.setItem('sp_token', token);
    else localStorage.removeItem('sp_token');
    if (user) localStorage.setItem('sp_user', JSON.stringify(user));
    else localStorage.removeItem('sp_user');
    set({ token, user });
  },
  setSelectedSymbol: (selectedSymbol) => set({ selectedSymbol }),
  setChatOpen: (chatOpen) => set({ chatOpen }),
  setLiveConnected: (liveConnected) => set({ liveConnected }),
  setLastWsEvent: (lastWsEvent) => set({ lastWsEvent }),
}));
