import React, { useCallback, useEffect, useState } from "react";
import {
  TrendingUp,
  Wallet,
  Award,
  AlertTriangle,
  BarChart2,
  Edit3,
  XCircle,
} from "lucide-react";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";
import {
  fetchListingPerformance,
  fetchPaperPerformance,
  updateListingPrices,
} from "../services/api";
import type { ListingPerformanceRow, PaperPerformanceResponse } from "../types/ipo";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";
import { formatINR, formatIndianDate } from "../utils/formatters";

export const PerformanceAnalyticsPage: React.FC = () => {
  const [perf, setPerf] = useState<PaperPerformanceResponse | null>(null);
  const [listings, setListings] = useState<ListingPerformanceRow[]>([]);
  const [boardFilter, setBoardFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Edit listing milestone modal
  const [editTarget, setEditTarget] = useState<ListingPerformanceRow | null>(null);
  const [issueP, setIssueP] = useState("");
  const [openP, setOpenP] = useState("");
  const [close1D, setClose1D] = useState("");
  const [price1W, setPrice1W] = useState("");
  const [price1M, setPrice1M] = useState("");
  const [price3M, setPrice3M] = useState("");
  const [savingPrices, setSavingPrices] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [pRes, lRes] = await Promise.all([
        fetchPaperPerformance(),
        fetchListingPerformance(boardFilter),
      ]);
      setPerf(pRes);
      setListings(lRes);
    } catch {
      setError("Could not load portfolio & listing performance analytics.");
    } finally {
      setLoading(false);
    }
  }, [boardFilter]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openEditor = (row: ListingPerformanceRow) => {
    setEditTarget(row);
    setIssueP(row.issue_price !== null ? String(row.issue_price) : "");
    setOpenP(row.listing_open_price !== null ? String(row.listing_open_price) : "");
    setClose1D(row.first_day_close_price !== null ? String(row.first_day_close_price) : "");
    setPrice1W(row.one_week_price !== null ? String(row.one_week_price) : "");
    setPrice1M(row.one_month_price !== null ? String(row.one_month_price) : "");
    setPrice3M(row.three_month_price !== null ? String(row.three_month_price) : "");
  };

  const handleSaveListing = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setSavingPrices(true);
    try {
      await updateListingPrices(editTarget.ipo_id, {
        issue_price: issueP.trim() !== "" ? Number(issueP) : null,
        listing_open_price: openP.trim() !== "" ? Number(openP) : null,
        first_day_close_price: close1D.trim() !== "" ? Number(close1D) : null,
        one_week_price: price1W.trim() !== "" ? Number(price1W) : null,
        one_month_price: price1M.trim() !== "" ? Number(price1M) : null,
        three_month_price: price3M.trim() !== "" ? Number(price3M) : null,
        source_name: "Manual Official Exchange Check",
        freshness_status: "manual",
      });
      setEditTarget(null);
      await loadData();
    } catch {
      setError("Failed to update listing milestone prices.");
    } finally {
      setSavingPrices(false);
    }
  };

  const formatPct = (val: number | null) => {
    if (val === null || val === undefined) return "Unavailable";
    return `${val >= 0 ? "+" : ""}${val.toFixed(2)}%`;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">
            Portfolio Analytics &amp; Listing Performance
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Simulated paper trading metrics and post-listing return milestones (1D / 1W / 1M / 3M).
          </p>
        </div>
        <StatusBadge variant="amber">SIMULATED RETURNS — NOT REAL MONEY</StatusBadge>
      </div>

      {perf && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-semibold">{perf.simulation_disclaimer}</p>
            <p className="mt-0.5 opacity-90">{perf.cost_disclosure}</p>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
          {error}
        </div>
      )}

      {loading && !perf ? (
        <p className="py-8 text-center text-sm text-slate-500">Loading analytics...</p>
      ) : (
        perf && (
          <>
            {/* 8 Key Portfolio Analytics Metrics */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Virtual Capital"
                value={formatINR(perf.virtual_capital)}
                subtext={`Available: ${formatINR(perf.available_virtual_capital)}`}
                icon={Wallet}
              />
              <StatCard
                label="Allocated Capital"
                value={formatINR(perf.total_amount_allocated)}
                subtext={`Portfolio Value: ${formatINR(perf.portfolio_value)}`}
                icon={BarChart2}
              />
              <StatCard
                label="Total Hypothetical P&L"
                value={formatINR(perf.total_hypothetical_pnl)}
                subtext={`Gross Realized: ${formatINR(perf.total_gross_pnl)}`}
                icon={TrendingUp}
                tone={
                  perf.total_hypothetical_pnl > 0
                    ? "positive"
                    : perf.total_hypothetical_pnl < 0
                      ? "negative"
                      : "default"
                }
              />
              <StatCard
                label="Win / Loss Ratio"
                value={
                  perf.win_loss_ratio !== null ? `${perf.win_loss_ratio.toFixed(2)}` : "Unavailable"
                }
                subtext={`${perf.win_count}W / ${perf.loss_count}L (${
                  perf.win_rate_pct !== null ? `${perf.win_rate_pct}%` : "No exits"
                })`}
                icon={Award}
              />
              <StatCard
                label="Avg Listing Gain %"
                value={formatPct(perf.average_listing_gain_pct)}
                subtext={`Across ${perf.closed_trades_count} exited trade(s)`}
                icon={TrendingUp}
                tone={
                  (perf.average_listing_gain_pct ?? 0) > 0
                    ? "positive"
                    : (perf.average_listing_gain_pct ?? 0) < 0
                      ? "negative"
                      : "default"
                }
              />
              <StatCard
                label="Worst Hypothetical Loss"
                value={formatINR(perf.worst_hypothetical_loss)}
                subtext="Single-trade worst net P&L"
                icon={AlertTriangle}
                tone={perf.worst_hypothetical_loss < 0 ? "negative" : "default"}
              />
              <StatCard
                label="Max Drawdown (INR)"
                value={formatINR(perf.max_drawdown_inr)}
                subtext="Peak-to-trough virtual equity"
                icon={AlertTriangle}
                tone={perf.max_drawdown_inr > 0 ? "negative" : "default"}
              />
              <StatCard
                label="Max Drawdown (%)"
                value={`${perf.max_drawdown_pct.toFixed(2)}%`}
                subtext="Simulated equity drawdown"
                icon={AlertTriangle}
                tone={perf.max_drawdown_pct > 0 ? "negative" : "default"}
              />
            </div>

            {/* Equity Curve & IPO-Wise / Monthly Performance Charts */}
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
                <h3 className="mb-4 text-sm font-semibold">Simulated Portfolio Equity Curve (₹)</h3>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={perf.equity_curve}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                      <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#94A3B8" }} />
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
                      <Area
                        type="monotone"
                        dataKey="portfolio_value"
                        stroke="#22C55E"
                        fill="#22C55E"
                        fillOpacity={0.2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
                <h3 className="mb-4 text-sm font-semibold">
                  IPO-Wise Gross vs Estimated Net P&amp;L (₹)
                </h3>
                {perf.ipo_wise_performance.length === 0 ? (
                  <p className="py-16 text-center text-xs text-slate-500">
                    Exit an allotted paper application in the Paper Trading page to plot IPO-wise and monthly returns.
                  </p>
                ) : (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={perf.ipo_wise_performance}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                        <XAxis dataKey="company_name" tick={{ fontSize: 10, fill: "#94A3B8" }} />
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
                        <Bar dataKey="gross_pnl" name="Gross P&L" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                        <Bar
                          dataKey="estimated_net_pnl"
                          name="Est. Net P&L"
                          fill="#22C55E"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </section>
            </div>
          </>
        )
      )}

      {/* IPO Listing Performance Tracker Table */}
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold">IPO Listing Performance Tracker</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Formula: ((Listing Price - Issue Price) / Issue Price) × 100
            </p>
          </div>
          <select
            value={boardFilter}
            onChange={(e) => setBoardFilter(e.target.value)}
            aria-label="Filter listing tracker by board"
            className="cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
          >
            <option value="ALL">Mainboard &amp; SME</option>
            <option value="MAINBOARD">Mainboard</option>
            <option value="SME">SME</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-[#1A1E2F]/60 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3 font-medium">Company</th>
                <th className="px-4 py-3 font-medium text-right">Issue Price</th>
                <th className="px-4 py-3 font-medium text-right">Listing Open</th>
                <th className="px-4 py-3 font-medium text-right">Listing Gain %</th>
                <th className="px-4 py-3 font-medium text-right">Day 1 Close</th>
                <th className="px-4 py-3 font-medium text-right">1-Week</th>
                <th className="px-4 py-3 font-medium text-right">1-Month</th>
                <th className="px-4 py-3 font-medium text-right">3-Month</th>
                <th className="px-4 py-3 font-medium text-right">Update</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {listings.map((row) => (
                <tr key={row.ipo_id}>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1.5 font-medium">
                      <span>{row.company_name}</span>
                      {row.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                    </div>
                    <p className="font-numeric text-[11px] text-slate-500">
                      {row.board_type} • Listed: {formatIndianDate(row.listing_date)}
                    </p>
                  </td>
                  <td className="px-4 py-3 text-right font-numeric">{formatINR(row.issue_price)}</td>
                  <td className="px-4 py-3 text-right font-numeric">
                    {formatINR(row.listing_open_price)}
                  </td>
                  <td className="px-4 py-3 text-right font-numeric font-semibold">
                    {row.listing_gain_pct !== null ? (
                      <span
                        className={
                          row.listing_gain_pct >= 0
                            ? "text-emerald-600 dark:text-emerald-400"
                            : "text-rose-500"
                        }
                      >
                        {formatPct(row.listing_gain_pct)}
                      </span>
                    ) : (
                      <span className="text-slate-400">Unavailable</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right font-numeric">
                    {formatINR(row.first_day_close_price)}
                  </td>
                  <td className="px-4 py-3 text-right font-numeric">
                    {row.one_week_price !== null
                      ? `${formatINR(row.one_week_price)} (${formatPct(row.one_week_pct)})`
                      : "Unavailable"}
                  </td>
                  <td className="px-4 py-3 text-right font-numeric">
                    {row.one_month_price !== null
                      ? `${formatINR(row.one_month_price)} (${formatPct(row.one_month_pct)})`
                      : "Unavailable"}
                  </td>
                  <td className="px-4 py-3 text-right font-numeric">
                    {row.three_month_price !== null
                      ? `${formatINR(row.three_month_price)} (${formatPct(row.three_month_pct)})`
                      : "Unavailable"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openEditor(row)}
                      className="inline-flex cursor-pointer items-center gap-1 rounded border border-slate-300 px-2 py-1 text-[11px] hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      <Edit3 className="h-3 w-3" />
                      <span>Prices</span>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Edit Listing Prices Modal */}
      {editTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleSaveListing}
            className="w-full max-w-lg space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-[#0E1223]"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold">
                Update Listing Prices — {editTarget.company_name}
              </h3>
              <button
                type="button"
                onClick={() => setEditTarget(null)}
                className="cursor-pointer text-slate-400 hover:text-slate-200"
              >
                <XCircle className="h-5 w-5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                ["Issue Price (₹)", issueP, setIssueP],
                ["Listing Open (₹)", openP, setOpenP],
                ["Day 1 Close (₹)", close1D, setClose1D],
                ["1-Week Price (₹)", price1W, setPrice1W],
                ["1-Month Price (₹)", price1M, setPrice1M],
                ["3-Month Price (₹)", price3M, setPrice3M],
              ].map(([label, val, setter]) => (
                <div key={label as string}>
                  <label className="block text-[11px] text-slate-500">{label as string}</label>
                  <input
                    type="number"
                    step="0.05"
                    value={val as string}
                    onChange={(e) => (setter as (v: string) => void)(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                  />
                </div>
              ))}
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditTarget(null)}
                className="cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={savingPrices}
                className="cursor-pointer rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
              >
                {savingPrices ? "Saving..." : "Save Milestones"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
