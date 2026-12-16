import React, { useEffect, useState } from "react";
import { X, Building2, Calendar, FileText, Info } from "lucide-react";
import { fetchIPODetail } from "../services/api";
import type { IPODetail } from "../types/ipo";
import {
  formatCrores,
  formatINR,
  formatIndianDate,
  formatISTTimestamp,
  formatMultiplier,
} from "../utils/formatters";
import { getIPOStatusBadge, StatusBadge } from "./StatusBadge";

interface IPODetailModalProps {
  ipoId: number | null;
  onClose: () => void;
}

export const IPODetailModal: React.FC<IPODetailModalProps> = ({ ipoId, onClose }) => {
  const [detail, setDetail] = useState<IPODetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (ipoId === null) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchIPODetail(ipoId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        if (!cancelled) setError("Could not load IPO details.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [ipoId]);

  if (ipoId === null) return null;

  const statusMeta = detail ? getIPOStatusBadge(detail.status) : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="IPO Details"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white/95 px-6 py-4 backdrop-blur dark:border-slate-800 dark:bg-[#0E1223]/95">
          <div className="flex items-center gap-3">
            <Building2 className="h-5 w-5 text-emerald-500" aria-hidden="true" />
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-50">
              {detail ? detail.company_name : "Loading IPO Details..."}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close IPO details"
            className="cursor-pointer rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-500 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6">
          {loading && (
            <p className="py-8 text-center text-sm text-slate-500 dark:text-slate-400">
              Fetching IPO record from SQLite...
            </p>
          )}
          {error && (
            <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-500">
              {error}
            </p>
          )}
          {detail && !loading && (
            <div className="space-y-6">
              {/* Badges & Source Attribution */}
              <div className="flex flex-wrap items-center gap-2">
                {detail.is_demo && <StatusBadge variant="demo">DEMO DATA</StatusBadge>}
                {statusMeta && (
                  <StatusBadge variant={statusMeta.variant}>{statusMeta.label}</StatusBadge>
                )}
                <StatusBadge variant="neutral">{detail.board_type}</StatusBadge>
                <StatusBadge variant="neutral">{detail.exchange}</StatusBadge>
                <span className="ml-auto text-xs text-slate-500 dark:text-slate-400">
                  Source: <strong className="text-slate-700 dark:text-slate-200">{detail.data_source}</strong> ({detail.source_freshness})
                </span>
              </div>

              {detail.is_demo && (
                <div className="flex items-start gap-2.5 rounded-lg border border-violet-500/30 bg-violet-500/10 p-3 text-xs text-violet-700 dark:text-violet-300">
                  <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>
                    This is a seeded historical sample record labeled as <strong>DEMO DATA</strong> for educational research and testing — not a live exchange feed.
                  </span>
                </div>
              )}

              {/* Identifiers & Offer Terms */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <DetailField label="NSE Symbol" value={detail.nse_symbol ?? "Unavailable"} mono />
                <DetailField label="BSE Symbol" value={detail.bse_symbol ?? "Unavailable"} mono />
                <DetailField label="ISIN" value={detail.isin ?? "Unavailable"} mono />
                <DetailField label="Industry" value={detail.industry ?? "Unavailable"} />
                <DetailField
                  label="Price Band"
                  value={
                    detail.price_band_min !== null && detail.price_band_max !== null
                      ? `${formatINR(detail.price_band_min, 0)} – ${formatINR(detail.price_band_max, 0)}`
                      : "Unavailable"
                  }
                  mono
                />
                <DetailField label="Issue Price" value={formatINR(detail.issue_price)} mono />
                <DetailField
                  label="Lot Size"
                  value={detail.lot_size !== null ? `${detail.lot_size} shares` : "Unavailable"}
                  mono
                />
                <DetailField
                  label="Min Application"
                  value={formatINR(detail.min_application_amount)}
                  mono
                />
                <DetailField label="Issue Size" value={formatCrores(detail.issue_size_cr)} mono />
                <DetailField label="Fresh Issue" value={formatCrores(detail.fresh_issue_cr)} mono />
                <DetailField label="Offer For Sale (OFS)" value={formatCrores(detail.ofs_amount_cr)} mono />
                <DetailField label="Registrar" value={detail.registrar ?? "Unavailable"} />
              </div>

              {/* Dates */}
              <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800 dark:bg-[#1A1E2F]/50">
                <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  <Calendar className="h-4 w-4" aria-hidden="true" />
                  <span>IPO Timeline (IST)</span>
                </div>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                  <DetailField label="Opening Date" value={formatIndianDate(detail.opening_date)} mono />
                  <DetailField label="Closing Date" value={formatIndianDate(detail.closing_date)} mono />
                  <DetailField label="Allotment Date" value={formatIndianDate(detail.allotment_date)} mono />
                  <DetailField label="Listing Date" value={formatIndianDate(detail.listing_date)} mono />
                </div>
              </div>

              {/* Subscription & Listing Summary */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Subscription Snapshot ({detail.latest_subscription?.freshness_status ?? "unavailable"})
                  </h3>
                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <DetailField
                      label="Retail"
                      value={formatMultiplier(detail.latest_subscription?.retail_sub)}
                      mono
                    />
                    <DetailField
                      label="NII"
                      value={formatMultiplier(detail.latest_subscription?.nii_sub)}
                      mono
                    />
                    <DetailField
                      label="QIB"
                      value={formatMultiplier(detail.latest_subscription?.qib_sub)}
                      mono
                    />
                    <DetailField
                      label="Total"
                      value={formatMultiplier(detail.latest_subscription?.total_sub)}
                      mono
                    />
                  </div>
                </div>

                <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Listing Performance
                  </h3>
                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <DetailField
                      label="Listing Open"
                      value={formatINR(detail.listing_price?.listing_open_price)}
                      mono
                    />
                    <DetailField
                      label="Day 1 Close"
                      value={formatINR(detail.listing_price?.first_day_close_price)}
                      mono
                    />
                    <DetailField
                      label="Listing Gain %"
                      value={
                        detail.listing_price?.listing_gain_pct !== null &&
                        detail.listing_price?.listing_gain_pct !== undefined
                          ? `${detail.listing_price.listing_gain_pct >= 0 ? "+" : ""}${detail.listing_price.listing_gain_pct.toFixed(2)}%`
                          : "Unavailable"
                      }
                      mono
                    />
                    <DetailField
                      label="Research Status"
                      value={detail.analysis_classification}
                    />
                  </div>
                </div>
              </div>

              {/* Documents & Timestamp */}
              <div className="space-y-2 border-t border-slate-200 pt-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                    <span>DRHP: {detail.drhp_url ? <a href={detail.drhp_url} target="_blank" rel="noreferrer" className="text-emerald-500 underline">View</a> : "Unavailable"}</span>
                    <span>RHP: {detail.rhp_url ? <a href={detail.rhp_url} target="_blank" rel="noreferrer" className="text-emerald-500 underline">View</a> : "Unavailable"}</span>
                  </div>
                  <span>Retrieved: {formatISTTimestamp(detail.retrieved_at)}</span>
                </div>
                {detail.documents.length > 0 && (
                  <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Attached Filings ({detail.documents.length})
                    </p>
                    <ul className="space-y-1">
                      {detail.documents.map((doc) => (
                        <li key={doc.id} className="flex items-center justify-between gap-2">
                          <span className="truncate">{doc.doc_type}: {doc.title}</span>
                          {doc.url && (
                            <a
                              href={doc.url}
                              target="_blank"
                              rel="noreferrer"
                              className="shrink-0 font-medium text-emerald-500 hover:underline"
                            >
                              Open
                            </a>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

const DetailField: React.FC<{ label: string; value: string; mono?: boolean }> = ({
  label,
  value,
  mono = false,
}) => (
  <div>
    <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
      {label}
    </p>
    <p
      className={`mt-0.5 text-sm font-medium text-slate-900 dark:text-slate-100 ${
        mono ? "font-numeric" : ""
      }`}
    >
      {value}
    </p>
  </div>
);
