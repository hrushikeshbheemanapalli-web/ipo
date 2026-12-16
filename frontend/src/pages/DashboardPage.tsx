import React from "react";
import {
  Layers,
  Clock,
  CheckCircle2,
  Hourglass,
  TrendingUp,
  Wallet,
  LineChart,
  Database,
  Activity,
  BarChart2,
  AlertTriangle,
  RefreshCw,
  Upload,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";
import type { DashboardSummary, ProviderSyncResponse } from "../types/ipo";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";
import { formatINR, formatISTTimestamp, formatMultiplier } from "../utils/formatters";
import type { NavRoute } from "../layouts/DashboardLayout";

interface DashboardPageProps {
  summary: DashboardSummary | null;
  loading: boolean;
  error: string | null;
  syncing: boolean;
  lastSyncResult: ProviderSyncResponse | null;
  onSyncProviders: () => void;
  onOpenImport: () => void;
  onNavigate: (route: NavRoute) => void;
  onSelectIPO: (ipoId: number) => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({
  summary,
  loading,
  error,
  syncing,
  lastSyncResult,
  onSyncProviders,
  onOpenImport,
  onNavigate,
  onSelectIPO,
}) => {
  if (loading && !summary) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-[#0E1223] dark:text-slate-400">
        Loading Indian IPO Intelligence Dashboard...
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-6 text-sm text-rose-600 dark:text-rose-400">
        {error ?? "Unable to reach the FastAPI backend."}
      </div>
    );
  }

  const pnlTone =
    summary.portfolio.total_simulated_pnl > 0
      ? "positive"
      : summary.portfolio.total_simulated_pnl < 0
        ? "negative"
        : "default";

  const chartData = summary.latest_subscriptions.map((s) => ({
    name:
      s.company_name.length > 16
        ? s.company_name.slice(0, 14) + "…"
        : s.company_name,
    Retail: s.retail_sub ?? 0,
    NII: s.nii_sub ?? 0,
    QIB: s.qib_sub ?? 0,
  }));

  return (
    <div className="space-y-6">
      {/* Header & Demo Data Notice */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">Market &amp; Paper Portfolio Overview</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Educational Indian IPO research hub — all simulated capital &amp; P&amp;L are virtual.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {summary.demo_records_count > 0 && (
            <StatusBadge variant="demo">
              Demo Records: {summary.demo_records_count}
            </StatusBadge>
          )}
          <StatusBadge variant={summary.live_records_count > 0 ? "green" : "neutral"}>
            Tracked IPOs: {summary.live_records_count}
          </StatusBadge>
          <button
            type="button"
            onClick={onSyncProviders}
            disabled={syncing}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            <span>{syncing ? "Syncing..." : "Sync Free Sources"}</span>
          </button>
          <button
            type="button"
            onClick={onOpenImport}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Upload className="h-3.5 w-3.5" />
            <span>Import CSV/JSON</span>
          </button>
        </div>
      </div>

      {lastSyncResult && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-700 dark:text-emerald-300">
          Synced at {formatISTTimestamp(lastSyncResult.synced_at_ist)} —{" "}
          <strong>{lastSyncResult.total_ipos_processed}</strong> IPOs processed,{" "}
          <strong>{lastSyncResult.total_subscriptions_saved}</strong> subscription snapshots saved,{" "}
          <strong>{lastSyncResult.total_documents_linked}</strong> SEBI docs linked.
        </div>
      )}

      {summary.demo_records_count > 0 && summary.live_records_count === 0 && (
        <div className="flex items-start gap-3 rounded-xl border border-violet-500/30 bg-violet-500/10 p-4 text-xs text-violet-800 dark:text-violet-300">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <div>
            <p className="font-semibold">Phase 1 Seeded Historical Demo Dataset Active</p>
            <p className="mt-0.5 opacity-90">
              Currently displaying {summary.demo_records_count} labeled historical demo IPO records for verification. Live free IPO feeds (NSE, BSE, SEBI, rahulgokhale.in, ipos.markets) connect in Phase 2.
            </p>
          </div>
        </div>
      )}

      {/* KPI Grid (7 Core Metrics) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Total IPOs Tracked"
          value={summary.total_ipos_tracked}
          subtext={
            summary.demo_records_count > 0
              ? `${summary.demo_records_count} demo • ${summary.live_records_count} original`
              : `${summary.live_records_count} original IPO records`
          }
          icon={Layers}
        />
        <StatCard
          label="Upcoming IPOs"
          value={summary.upcoming_ipos}
          subtext="Scheduled to open"
          icon={Clock}
          tone="default"
        />
        <StatCard
          label="Currently Open IPOs"
          value={summary.open_ipos}
          subtext="Accepting paper bids"
          icon={CheckCircle2}
          tone={summary.open_ipos > 0 ? "positive" : "default"}
        />
        <StatCard
          label="Awaiting Allotment"
          value={summary.closed_awaiting_allotment}
          subtext="Closed, pre-allotment"
          icon={Hourglass}
          tone={summary.closed_awaiting_allotment > 0 ? "amber" : "default"}
        />
        <StatCard
          label="Recently Listed IPOs"
          value={summary.recently_listed_ipos}
          subtext="Post-listing tracked"
          icon={TrendingUp}
        />
        <StatCard
          label="Paper Portfolio Value"
          value={formatINR(summary.portfolio.portfolio_value)}
          subtext={`Available: ${formatINR(summary.portfolio.available_capital)}`}
          icon={Wallet}
        />
        <StatCard
          label="Total Simulated P&L"
          value={formatINR(summary.portfolio.total_simulated_pnl)}
          subtext="Virtual simulation only (not real ₹)"
          icon={LineChart}
          tone={pnlTone}
        />
        <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Quick Navigation
            </p>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Inspect all tracked Mainboard &amp; SME IPOs with search and filters.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate("tracker")}
            className="mt-3 w-full cursor-pointer rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-emerald-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          >
            Open IPO Tracker
          </button>
        </div>
      </div>

      {/* Subscription Chart & Latest Updates */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-emerald-500" aria-hidden="true" />
              <h3 className="text-sm font-semibold">Latest Subscription Multipliers (x)</h3>
            </div>
            <StatusBadge
              variant={
                summary.latest_subscriptions.some((s) => s.is_demo)
                  ? "demo"
                  : chartData.length > 0
                    ? "green"
                    : "neutral"
              }
            >
              {summary.latest_subscriptions.some((s) => s.is_demo)
                ? "Includes Demo"
                : chartData.length > 0
                  ? "Original / Synced"
                  : "Unavailable"}
            </StatusBadge>
          </div>
          {chartData.length === 0 ? (
            <p className="py-12 text-center text-sm text-slate-500 dark:text-slate-400">
              No subscription snapshots available yet.
            </p>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#94A3B8" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#94A3B8" }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0E1223",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      color: "#F8FAFC",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="Retail" fill="#22C55E" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="NII" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="QIB" fill="#A855F7" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        {/* Latest Subscription Updates Table */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <BarChart2 className="h-4 w-4 text-sky-500" aria-hidden="true" />
              <h3 className="text-sm font-semibold">Latest Subscription Updates</h3>
            </div>
            <span className="text-xs text-slate-500 dark:text-slate-400">Category-wise</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="pb-2 font-medium">Company</th>
                  <th className="pb-2 font-medium text-right">Retail</th>
                  <th className="pb-2 font-medium text-right">NII</th>
                  <th className="pb-2 font-medium text-right">QIB</th>
                  <th className="pb-2 font-medium text-right">Total</th>
                  <th className="pb-2 font-medium text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {summary.latest_subscriptions.map((row) => (
                  <tr
                    key={row.ipo_id}
                    onClick={() => onSelectIPO(row.ipo_id)}
                    className="cursor-pointer transition-colors hover:bg-slate-50 dark:hover:bg-[#1A1E2F]"
                  >
                    <td className="py-2.5 pr-2 font-medium text-slate-900 dark:text-slate-100">
                      <div className="flex items-center gap-2">
                        <span className="truncate max-w-[160px]">{row.company_name}</span>
                        {row.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                      </div>
                    </td>
                    <td className="py-2.5 text-right font-numeric">
                      {formatMultiplier(row.retail_sub)}
                    </td>
                    <td className="py-2.5 text-right font-numeric">
                      {formatMultiplier(row.nii_sub)}
                    </td>
                    <td className="py-2.5 text-right font-numeric">
                      {formatMultiplier(row.qib_sub)}
                    </td>
                    <td className="py-2.5 text-right font-numeric font-semibold text-emerald-600 dark:text-emerald-400">
                      {formatMultiplier(row.total_sub)}
                    </td>
                    <td className="py-2.5 text-right uppercase text-[10px] text-slate-500 dark:text-slate-400">
                      {row.freshness_status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {/* IPO Analysis History & Data Source Health */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-semibold">IPO Analysis History</h3>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Scoring Engine activates in Phase 3
            </span>
          </div>
          <div className="space-y-2.5">
            {summary.analysis_history.map((item) => (
              <div
                key={item.ipo_id}
                onClick={() => onSelectIPO(item.ipo_id)}
                className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-200 p-3 transition-colors hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-[#1A1E2F]"
              >
                <div className="min-w-0 pr-3">
                  <div className="flex items-center gap-2">
                    <p className="truncate text-sm font-medium">{item.company_name}</p>
                    {item.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                    Confidence: <span className="font-numeric">{item.confidence_score.toFixed(0)}%</span> • {formatISTTimestamp(item.computed_at)}
                  </p>
                </div>
                <div className="text-right shrink-0">
                  <StatusBadge variant="neutral">{item.classification}</StatusBadge>
                  <p className="mt-1 font-numeric text-xs text-slate-500 dark:text-slate-400">
                    {item.total_score !== null ? `${item.total_score.toFixed(1)}/100` : "Unavailable"}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-emerald-500" aria-hidden="true" />
              <h3 className="text-sm font-semibold">Data Source Health (Free Sources)</h3>
            </div>
            <span className="text-xs text-slate-500 dark:text-slate-400">Zero paid APIs</span>
          </div>
          <div className="space-y-2.5">
            {summary.data_sources.map((src) => (
              <div
                key={src.name}
                className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium">{src.name}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {src.category} • {src.notes}
                  </p>
                  {src.last_checked_at && (
                    <p className="mt-0.5 font-numeric text-[11px] text-slate-400">
                      Checked: {formatISTTimestamp(src.last_checked_at)}
                    </p>
                  )}
                </div>
                <StatusBadge
                  variant={
                    src.status === "healthy"
                      ? "green"
                      : src.status === "cached"
                        ? "blue"
                        : src.status === "blocked" || src.status === "timeout" || src.status === "degraded"
                          ? "red"
                          : "amber"
                  }
                >
                  {src.status === "not_synced" ? "Not Synced" : src.status}
                </StatusBadge>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
};
