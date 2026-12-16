import { useCallback, useEffect, useState } from "react";
import { DashboardLayout, type NavRoute } from "./layouts/DashboardLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { IPOTrackerPage } from "./pages/IPOTrackerPage";
import { FundamentalsAnalysisPage } from "./pages/FundamentalsAnalysisPage";
import { SubscriptionsPage } from "./pages/SubscriptionsPage";
import { PaperTradingPage } from "./pages/PaperTradingPage";
import { PerformanceAnalyticsPage } from "./pages/PerformanceAnalyticsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { IPODetailModal } from "./components/IPODetailModal";
import { ManualImportModal } from "./components/ManualImportModal";
import { fetchDashboardSummary, syncProviders } from "./services/api";
import { useTheme } from "./hooks/useTheme";
import type { DashboardSummary, ProviderSyncResponse } from "./types/ipo";
import { formatISTTimestamp } from "./utils/formatters";

export function App() {
  const { theme, setTheme, toggleTheme } = useTheme("dark");
  const [route, setRoute] = useState<NavRoute>("dashboard");
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedIPOId, setSelectedIPOId] = useState<number | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [lastSyncResult, setLastSyncResult] = useState<ProviderSyncResponse | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);

  const loadSummary = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchDashboardSummary()
      .then((res) => setSummary(res))
      .catch(() =>
        setError(
          "Could not connect to FastAPI backend at /api. Make sure uvicorn is running on port 8000."
        )
      )
      .finally(() => setLoading(false));
  }, []);

  const handleSyncProviders = useCallback(async () => {
    setSyncing(true);
    try {
      const res = await syncProviders(false);
      setLastSyncResult(res);
      setRefreshToken((t) => t + 1);
      loadSummary();
    } catch {
      setError("Provider sync failed. Check backend logs or use Manual CSV/JSON Import.");
    } finally {
      setSyncing(false);
    }
  }, [loadSummary]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  return (
    <DashboardLayout
      activeRoute={route}
      onNavigate={setRoute}
      theme={theme}
      onToggleTheme={toggleTheme}
      serverTimeIST={summary ? formatISTTimestamp(summary.server_time_ist) : undefined}
    >
      {route === "dashboard" && (
        <DashboardPage
          summary={summary}
          loading={loading}
          error={error}
          syncing={syncing}
          lastSyncResult={lastSyncResult}
          onSyncProviders={handleSyncProviders}
          onOpenImport={() => setImportOpen(true)}
          onNavigate={setRoute}
          onSelectIPO={setSelectedIPOId}
        />
      )}

      {route === "tracker" && (
        <IPOTrackerPage
          refreshToken={refreshToken}
          syncing={syncing}
          onSyncProviders={handleSyncProviders}
          onOpenImport={() => setImportOpen(true)}
          onSelectIPO={setSelectedIPOId}
        />
      )}

      {route === "analysis" && <FundamentalsAnalysisPage />}

      {route === "subscriptions" && <SubscriptionsPage />}

      {route === "paper-trading" && <PaperTradingPage onPortfolioUpdated={loadSummary} />}

      {route === "performance" && <PerformanceAnalyticsPage />}

      {route === "settings" && (
        <SettingsPage
          theme={theme}
          onSetTheme={setTheme}
          onSettingsUpdated={loadSummary}
        />
      )}

      <IPODetailModal
        ipoId={selectedIPOId}
        onClose={() => setSelectedIPOId(null)}
      />

      <ManualImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onSuccess={() => {
          setRefreshToken((t) => t + 1);
          loadSummary();
        }}
      />
    </DashboardLayout>
  );
}

export default App;
