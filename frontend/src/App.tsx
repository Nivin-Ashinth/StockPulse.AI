import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Layout } from './components/Layout';
import { OverviewPage } from './pages/OverviewPage';
import { MarketWatchPage } from './pages/MarketWatchPage';
import { StockAnalysisPage } from './pages/StockAnalysisPage';
import { InvestigationsPage } from './pages/InvestigationsPage';
import { NewsSentimentPage } from './pages/NewsSentimentPage';
import { SectorAnalysisPage } from './pages/SectorAnalysisPage';
import { TechnicalAnalysisPage } from './pages/TechnicalAnalysisPage';
import { AgentMonitorPage } from './pages/AgentMonitorPage';
import { WatchlistPage } from './pages/WatchlistPage';
import { HistoricalReportsPage } from './pages/HistoricalReportsPage';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15000,
      retry: 1,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<OverviewPage />} />
            <Route path="market-watch" element={<MarketWatchPage />} />
            <Route path="stock-analysis" element={<StockAnalysisPage />} />
            <Route path="investigations" element={<InvestigationsPage />} />
            <Route path="investigations/:id" element={<InvestigationsPage />} />
            <Route path="news-sentiment" element={<NewsSentimentPage />} />
            <Route path="sector-analysis" element={<SectorAnalysisPage />} />
            <Route path="technical-analysis" element={<TechnicalAnalysisPage />} />
            <Route path="agent-monitor" element={<AgentMonitorPage />} />
            <Route path="watchlist" element={<WatchlistPage />} />
            <Route path="historical-reports" element={<HistoricalReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
