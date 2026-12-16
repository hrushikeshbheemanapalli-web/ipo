import React, { useEffect, useState } from "react";
import { Search, ArrowUpDown, Eye, RefreshCw, Upload } from "lucide-react";
import { fetchIPOs } from "../services/api";
import type { IPOItem } from "../types/ipo";
import {
  formatCrores,
  formatINR,
  formatIndianDate,
  formatMultiplier,
} from "../utils/formatters";
import { getIPOStatusBadge, StatusBadge } from "../components/StatusBadge";

interface IPOTrackerPageProps {
  refreshToken: number;
  syncing: boolean;
  onSyncProviders: () => void;
  onOpenImport: () => void;
  onSelectIPO: (ipoId: number) => void;
}

export const IPOTrackerPage: React.FC<IPOTrackerPageProps> = ({
  refreshToken,
  syncing,
  onSyncProviders,
  onOpenImport,
  onSelectIPO,
}) => {
  const [items, setItems] = useState<IPOItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [exchangeFilter, setExchangeFilter] = useState("ALL");
  const [boardFilter, setBoardFilter] = useState("ALL");
  const [sortOrder, setSortOrder] = useState<"desc" | "asc">("desc");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const timer = setTimeout(() => {
      fetchIPOs({
        search: search || undefined,
        status: statusFilter,
        exchange: exchangeFilter,
        board_type: boardFilter,
        sort_order: sortOrder,
      })
        .then((res) => {
          if (!cancelled) setItems(res.items);
        })
        .catch(() => {
          if (!cancelled) setError("Failed to fetch IPO records.");
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }, 150);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [search, statusFilter, exchangeFilter, boardFilter, sortOrder, refreshToken]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">IPO Tracker (Mainboard &amp; SME)</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Search, filter, and inspect complete IPO metadata, lot sizes, and offer structures.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-numeric text-xs text-slate-500 dark:text-slate-400">
            Showing {items.length} record{items.length === 1 ? "" : "s"}
          </span>
          <button
            type="button"
            onClick={onSyncProviders}
            disabled={syncing}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            <span>{syncing ? "Syncing..." : "Sync Sources"}</span>
          </button>
          <button
            type="button"
            onClick={onOpenImport}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Upload className="h-3.5 w-3.5" />
            <span>Import</span>
          </button>
        </div>
      </div>

      {/* Filters Toolbar */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-[#0E1223] md:grid-cols-2 lg:grid-cols-5">
        <div className="relative lg:col-span-2">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search company, NSE/BSE symbol, ISIN, industry..."
            aria-label="Search IPOs"
            className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by IPO status"
          className="cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
        >
          <option value="ALL">All Statuses</option>
          <option value="UPCOMING">Upcoming</option>
          <option value="OPEN">Open</option>
          <option value="CLOSED_AWAITING_ALLOTMENT">Awaiting Allotment</option>
          <option value="LISTED">Listed</option>
        </select>

        <select
          value={boardFilter}
          onChange={(e) => setBoardFilter(e.target.value)}
          aria-label="Filter by Mainboard or SME"
          className="cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
        >
          <option value="ALL">Mainboard &amp; SME</option>
          <option value="MAINBOARD">Mainboard Only</option>
          <option value="SME">SME Only</option>
        </select>

        <div className="flex gap-2">
          <select
            value={exchangeFilter}
            onChange={(e) => setExchangeFilter(e.target.value)}
            aria-label="Filter by Exchange"
            className="flex-1 cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
          >
            <option value="ALL">All Exchanges</option>
            <option value="NSE">NSE</option>
            <option value="BSE">BSE</option>
          </select>

          <button
            type="button"
            onClick={() => setSortOrder((o) => (o === "desc" ? "asc" : "desc"))}
            title="Sort by opening date"
            aria-label="Toggle sort by opening date"
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <ArrowUpDown className="h-3.5 w-3.5" />
            <span>{sortOrder === "desc" ? "Newest" : "Oldest"}</span>
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
        {error ? (
          <p className="p-6 text-sm text-rose-500">{error}</p>
        ) : loading ? (
          <p className="p-8 text-center text-sm text-slate-500 dark:text-slate-400">
            Loading IPO records...
          </p>
        ) : items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-500 dark:text-slate-400">
            No IPO records match the selected filters.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-[#1A1E2F]/60 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-3 font-medium">Company</th>
                  <th className="px-4 py-3 font-medium">Board / Exch</th>
                  <th className="px-4 py-3 font-medium">Open – Close</th>
                  <th className="px-4 py-3 font-medium text-right">Price Band</th>
                  <th className="px-4 py-3 font-medium text-right">Min App</th>
                  <th className="px-4 py-3 font-medium text-right">Issue Size</th>
                  <th className="px-4 py-3 font-medium text-right">Sub</th>
                  <th className="px-4 py-3 font-medium text-right">Listing Gain</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {items.map((ipo) => {
                  const badge = getIPOStatusBadge(ipo.status);
                  const gain = ipo.listing_price?.listing_gain_pct;
                  return (
                    <tr
                      key={ipo.id}
                      onClick={() => onSelectIPO(ipo.id)}
                      className="cursor-pointer transition-colors hover:bg-slate-50 dark:hover:bg-[#1A1E2F]"
                    >
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-slate-900 dark:text-slate-100">
                            {ipo.company_name}
                          </span>
                          {ipo.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                        </div>
                        <p className="mt-0.5 font-numeric text-[11px] text-slate-500 dark:text-slate-400">
                          {ipo.nse_symbol ?? ipo.bse_symbol ?? "No Symbol"} • {ipo.industry ?? "Sector Unavailable"}
                        </p>
                      </td>
                      <td className="px-4 py-3">
                        <span className="font-medium">{ipo.board_type}</span>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400">
                          {ipo.exchange}
                        </p>
                      </td>
                      <td className="px-4 py-3 font-numeric whitespace-nowrap">
                        {formatIndianDate(ipo.opening_date)} – {formatIndianDate(ipo.closing_date)}
                      </td>
                      <td className="px-4 py-3 text-right font-numeric whitespace-nowrap">
                        {ipo.price_band_min !== null && ipo.price_band_max !== null
                          ? `${formatINR(ipo.price_band_min, 0)}–${formatINR(ipo.price_band_max, 0)}`
                          : "Unavailable"}
                      </td>
                      <td className="px-4 py-3 text-right font-numeric whitespace-nowrap">
                        {formatINR(ipo.min_application_amount, 0)}
                      </td>
                      <td className="px-4 py-3 text-right font-numeric whitespace-nowrap">
                        {formatCrores(ipo.issue_size_cr)}
                      </td>
                      <td className="px-4 py-3 text-right font-numeric">
                        {formatMultiplier(ipo.latest_subscription?.total_sub)}
                      </td>
                      <td className="px-4 py-3 text-right font-numeric font-semibold">
                        {gain !== null && gain !== undefined ? (
                          <span
                            className={
                              gain >= 0
                                ? "text-emerald-600 dark:text-emerald-400"
                                : "text-rose-600 dark:text-rose-400"
                            }
                          >
                            {gain >= 0 ? "+" : ""}
                            {gain.toFixed(2)}%
                          </span>
                        ) : (
                          "Unavailable"
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge variant={badge.variant}>{badge.label}</StatusBadge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectIPO(ipo.id);
                          }}
                          aria-label={`View details for ${ipo.company_name}`}
                          className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          <Eye className="h-3.5 w-3.5" />
                          <span>View</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
