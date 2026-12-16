import React, { useCallback, useEffect, useState } from "react";
import { Activity, RefreshCw, PlusCircle, Clock, Info } from "lucide-react";
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
} from "recharts";
import {
  addSubscriptionSnapshot,
  fetchIPOs,
  fetchIPOSubscription,
  fetchSubscriptionComparison,
  syncSubscriptionFeed,
} from "../services/api";
import type {
  IPOItem,
  IPOSubscriptionHistoryResponse,
  SubscriptionComparisonRow,
} from "../types/ipo";
import { StatusBadge } from "../components/StatusBadge";
import { formatISTTimestamp, formatMultiplier } from "../utils/formatters";

function getFreshnessBadge(freshness: string): "green" | "blue" | "amber" | "demo" | "neutral" {
  switch (freshness) {
    case "live":
      return "green";
    case "final":
      return "blue";
    case "delayed":
    case "cached":
      return "amber";
    case "demo":
      return "demo";
    default:
      return "neutral";
  }
}

export const SubscriptionsPage: React.FC = () => {
  const [comparison, setComparison] = useState<SubscriptionComparisonRow[]>([]);
  const [allIpos, setAllIpos] = useState<IPOItem[]>([]);
  const [selectedIpoId, setSelectedIpoId] = useState<number | null>(null);
  const [historyData, setHistoryData] = useState<IPOSubscriptionHistoryResponse | null>(null);

  const [statusFilter, setStatusFilter] = useState("ALL");
  const [boardFilter, setBoardFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Manual snapshot form
  const [showAddForm, setShowAddForm] = useState(false);
  const [retailInput, setRetailInput] = useState("");
  const [niiInput, setNiiInput] = useState("");
  const [qibInput, setQibInput] = useState("");
  const [totalInput, setTotalInput] = useState("");
  const [freshnessInput, setFreshnessInput] = useState<"delayed" | "final" | "live">("delayed");
  const [sourceInput, setSourceInput] = useState("Manual Official Exchange Check");
  const [savingSnap, setSavingSnap] = useState(false);

  const loadComparison = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [comp, iposRes] = await Promise.all([
        fetchSubscriptionComparison({
          status: statusFilter,
          board_type: boardFilter,
          limit: 15,
        }),
        fetchIPOs({ sort_order: "desc" }),
      ]);
      setComparison(comp);
      setAllIpos(iposRes.items);
      if (selectedIpoId === null) {
        if (comp.length > 0) {
          setSelectedIpoId(comp[0].ipo_id);
        } else if (iposRes.items.length > 0) {
          setSelectedIpoId(iposRes.items[0].id);
        }
      }
    } catch {
      setError("Failed to load subscription comparison data.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, boardFilter, selectedIpoId]);

  const loadHistory = useCallback(async (ipoId: number) => {
    try {
      const res = await fetchIPOSubscription(ipoId);
      setHistoryData(res);
    } catch {
      setError("Failed to load subscription history for selected IPO.");
    }
  }, []);

  useEffect(() => {
    loadComparison();
  }, [loadComparison]);

  useEffect(() => {
    if (selectedIpoId !== null) {
      loadHistory(selectedIpoId);
    }
  }, [selectedIpoId, loadHistory]);

  const handleSyncFeed = async () => {
    setSyncing(true);
    setError(null);
    try {
      await syncSubscriptionFeed();
      await loadComparison();
      if (selectedIpoId !== null) {
        await loadHistory(selectedIpoId);
      }
    } catch {
      setError("Could not refresh subscription feed. You can still record official figures manually.");
    } finally {
      setSyncing(false);
    }
  };

  const handleAddSnapshot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedIpoId === null) return;
    setSavingSnap(true);
    setError(null);
    try {
      await addSubscriptionSnapshot(selectedIpoId, {
        retail_sub: retailInput.trim() !== "" ? Number(retailInput) : null,
        nii_sub: niiInput.trim() !== "" ? Number(niiInput) : null,
        qib_sub: qibInput.trim() !== "" ? Number(qibInput) : null,
        total_sub: totalInput.trim() !== "" ? Number(totalInput) : null,
        freshness_status: freshnessInput,
        source_name: sourceInput.trim() || "Manual Official Exchange Check",
      });
      setRetailInput("");
      setNiiInput("");
      setQibInput("");
      setTotalInput("");
      setShowAddForm(false);
      await loadComparison();
      await loadHistory(selectedIpoId);
    } catch {
      setError("Provide at least one valid subscription multiplier.");
    } finally {
      setSavingSnap(false);
    }
  };

  const comparisonChartData = comparison.slice(0, 10).map((r) => ({
    name: r.company_name.length > 14 ? r.company_name.slice(0, 12) + "…" : r.company_name,
    Retail: r.retail_sub ?? 0,
    NII: r.nii_sub ?? 0,
    QIB: r.qib_sub ?? 0,
    Total: r.total_sub ?? 0,
  }));

  const timelineChartData = (historyData?.history ?? []).map((h, idx) => ({
    label: h.snapshot_at ? formatISTTimestamp(h.snapshot_at).replace(" IST", "") : `#${idx + 1}`,
    Retail: h.retail_sub,
    NII: h.nii_sub,
    QIB: h.qib_sub,
    Total: h.total_sub,
  }));

  const formatDelta = (delta: number | null) => {
    if (delta === null) return "—";
    const sign = delta >= 0 ? "+" : "";
    return `${sign}${delta.toFixed(2)}x`;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">IPO Subscription Monitor</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Category-wise Retail, NII, QIB, and Total demand with historical snapshot tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleSyncFeed}
            disabled={syncing}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            <span>{syncing ? "Refreshing..." : "Refresh Subscription Feed"}</span>
          </button>
          <button
            type="button"
            onClick={() => setShowAddForm((v) => !v)}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <PlusCircle className="h-3.5 w-3.5" />
            <span>Record Snapshot</span>
          </button>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-sky-500/30 bg-sky-500/10 p-3.5 text-xs text-sky-800 dark:text-sky-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          Public APIs (<code className="font-numeric">ipos.markets</code>) supply periodic delayed or final exchange figures — every snapshot explicitly displays its freshness (<strong className="uppercase">delayed / final / demo / unavailable</strong>) and IST timestamp, never pretending to be a real-time tick stream.
        </span>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
          {error}
        </div>
      )}

      {/* Manual Snapshot Entry */}
      {showAddForm && (
        <form
          onSubmit={handleAddSnapshot}
          className="space-y-4 rounded-xl border border-emerald-500/30 bg-white p-5 shadow-sm dark:bg-[#0E1223]"
        >
          <h3 className="text-sm font-semibold">
            Record Official Subscription Snapshot (Selected IPO)
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
            <div>
              <label className="block text-[11px] text-slate-500">Retail (x)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={retailInput}
                onChange={(e) => setRetailInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-500">NII (x)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={niiInput}
                onChange={(e) => setNiiInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-500">QIB (x)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={qibInput}
                onChange={(e) => setQibInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-500">Total (x)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                value={totalInput}
                onChange={(e) => setTotalInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-500">Freshness</label>
              <select
                value={freshnessInput}
                onChange={(e) => setFreshnessInput(e.target.value as "delayed" | "final" | "live")}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              >
                <option value="delayed">Delayed</option>
                <option value="final">Final</option>
                <option value="live">Live</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-slate-500">Source</label>
              <input
                type="text"
                value={sourceInput}
                onChange={(e) => setSourceInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAddForm(false)}
              className="cursor-pointer rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingSnap}
              className="cursor-pointer rounded-lg bg-emerald-500 px-4 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
            >
              {savingSnap ? "Saving..." : "Save Snapshot"}
            </button>
          </div>
        </form>
      )}

      {/* Multi-IPO Comparison */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-emerald-500" />
            <h3 className="text-sm font-semibold">Category-Wise Subscription Comparison</h3>
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter comparison by status"
              className="cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
            >
              <option value="ALL">All Statuses</option>
              <option value="OPEN">Open</option>
              <option value="CLOSED_AWAITING_ALLOTMENT">Awaiting Allotment</option>
              <option value="LISTED">Listed</option>
            </select>
            <select
              value={boardFilter}
              onChange={(e) => setBoardFilter(e.target.value)}
              aria-label="Filter comparison by board"
              className="cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
            >
              <option value="ALL">Mainboard &amp; SME</option>
              <option value="MAINBOARD">Mainboard</option>
              <option value="SME">SME</option>
            </select>
          </div>
        </div>

        {loading ? (
          <p className="py-10 text-center text-xs text-slate-500">Loading subscription data...</p>
        ) : comparisonChartData.length === 0 ? (
          <p className="py-10 text-center text-xs text-slate-500">
            No subscription snapshots match the selected filters.
          </p>
        ) : (
          <div className="space-y-6">
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={comparisonChartData}>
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

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <tr>
                    <th className="pb-2 font-medium">Company</th>
                    <th className="pb-2 font-medium text-right">Retail</th>
                    <th className="pb-2 font-medium text-right">NII</th>
                    <th className="pb-2 font-medium text-right">QIB</th>
                    <th className="pb-2 font-medium text-right">Total</th>
                    <th className="pb-2 font-medium">Freshness</th>
                    <th className="pb-2 font-medium">Source &amp; Updated (IST)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {comparison.map((row) => (
                    <tr
                      key={row.ipo_id}
                      onClick={() => setSelectedIpoId(row.ipo_id)}
                      className={`cursor-pointer transition-colors hover:bg-slate-50 dark:hover:bg-[#1A1E2F] ${
                        selectedIpoId === row.ipo_id ? "bg-emerald-500/5" : ""
                      }`}
                    >
                      <td className="py-2.5 pr-3 font-medium">
                        <div className="flex items-center gap-2">
                          <span>{row.company_name}</span>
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
                      <td className="py-2.5">
                        <StatusBadge variant={getFreshnessBadge(row.freshness_status)}>
                          {row.freshness_status}
                        </StatusBadge>
                      </td>
                      <td className="py-2.5 text-[11px] text-slate-500 dark:text-slate-400">
                        <div>{row.source_name}</div>
                        <div className="font-numeric">{formatISTTimestamp(row.snapshot_at)}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Historical Snapshot Progression for Selected IPO */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-sky-500" />
            <h3 className="text-sm font-semibold">Historical Subscription Changes</h3>
          </div>
          <select
            value={selectedIpoId ?? ""}
            onChange={(e) => setSelectedIpoId(Number(e.target.value))}
            aria-label="Select IPO for historical subscription timeline"
            className="max-w-xs cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
          >
            {allIpos.map((ipo) => (
              <option key={ipo.id} value={ipo.id}>
                {ipo.is_demo ? "[DEMO] " : ""}
                {ipo.company_name}
              </option>
            ))}
          </select>
        </div>

        {!historyData || historyData.history.length === 0 ? (
          <p className="py-8 text-center text-xs text-slate-500">
            No subscription snapshots recorded for this IPO yet (Status: Unavailable). Use &ldquo;Record Snapshot&rdquo; or &ldquo;Refresh Subscription Feed&rdquo;.
          </p>
        ) : (
          <div className="space-y-6">
            {timelineChartData.length >= 2 && (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={timelineChartData}>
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
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line type="monotone" dataKey="Retail" stroke="#22C55E" strokeWidth={2} />
                    <Line type="monotone" dataKey="NII" stroke="#38BDF8" strokeWidth={2} />
                    <Line type="monotone" dataKey="QIB" stroke="#A855F7" strokeWidth={2} />
                    <Line type="monotone" dataKey="Total" stroke="#F59E0B" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <tr>
                    <th className="pb-2 font-medium">Timestamp (IST)</th>
                    <th className="pb-2 font-medium text-right">Retail</th>
                    <th className="pb-2 font-medium text-right">NII</th>
                    <th className="pb-2 font-medium text-right">QIB</th>
                    <th className="pb-2 font-medium text-right">Total</th>
                    <th className="pb-2 font-medium text-right">Total Change</th>
                    <th className="pb-2 font-medium">Freshness</th>
                    <th className="pb-2 font-medium">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {historyData.history.map((snap, idx) => (
                    <tr key={snap.id ?? idx}>
                      <td className="py-2 font-numeric">
                        {formatISTTimestamp(snap.snapshot_at)}
                      </td>
                      <td className="py-2 text-right font-numeric">
                        {formatMultiplier(snap.retail_sub)}
                      </td>
                      <td className="py-2 text-right font-numeric">
                        {formatMultiplier(snap.nii_sub)}
                      </td>
                      <td className="py-2 text-right font-numeric">
                        {formatMultiplier(snap.qib_sub)}
                      </td>
                      <td className="py-2 text-right font-numeric font-semibold">
                        {formatMultiplier(snap.total_sub)}
                      </td>
                      <td className="py-2 text-right font-numeric text-emerald-600 dark:text-emerald-400">
                        {formatDelta(snap.total_delta)}
                      </td>
                      <td className="py-2">
                        <StatusBadge variant={getFreshnessBadge(snap.freshness_status)}>
                          {snap.freshness_status}
                        </StatusBadge>
                      </td>
                      <td className="py-2 text-slate-500 dark:text-slate-400">{snap.source_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>
    </div>
  );
};
