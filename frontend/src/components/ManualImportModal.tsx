import React, { useState } from "react";
import { Upload, X, FileSpreadsheet, CheckCircle2, AlertCircle } from "lucide-react";
import { importManualFile, importManualText } from "../services/api";
import type { ManualImportResponse } from "../types/ipo";

interface ManualImportModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

const SAMPLE_CSV = `company_name,nse_symbol,bse_symbol,isin,exchange,board_type,industry,opening_date,closing_date,allotment_date,listing_date,price_band_min,price_band_max,lot_size,issue_size_cr,status
Example Tech IPO Ltd,EXAMPLETECH,,INE000Z01019,NSE,MAINBOARD,Software Services,2026-12-22,2026-12-24,2026-12-26,2026-12-30,190,200,75,350.0,UPCOMING`;

export const ManualImportModal: React.FC<ManualImportModalProps> = ({
  open,
  onClose,
  onSuccess,
}) => {
  const [format, setFormat] = useState<"csv" | "json">("csv");
  const [rawText, setRawText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<ManualImportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setResult(null);

    try {
      let res: ManualImportResponse;
      if (selectedFile) {
        res = await importManualFile(selectedFile);
      } else if (rawText.trim()) {
        res = await importManualText(format, rawText);
      } else {
        setError("Select a .csv/.json file or paste CSV/JSON rows first.");
        setSubmitting(false);
        return;
      }
      setResult(res);
      if (res.created_count + res.updated_count > 0) {
        onSuccess();
      }
    } catch {
      setError("Import failed. Check your CSV/JSON format and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Manual CSV or JSON IPO Import"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <FileSpreadsheet className="h-5 w-5 text-emerald-500" aria-hidden="true" />
            <h2 className="text-base font-semibold">Manual CSV / JSON IPO Import</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close import modal"
            className="cursor-pointer rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Fallback importer when official exchange pages (NSE/BSE) are blocked or offline. Records are validated, deduplicated via stable identifiers, and labeled <strong className="text-slate-700 dark:text-slate-200">Manual Import</strong>.
          </p>

          <div>
            <label className="block text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Upload .csv or .json file
            </label>
            <input
              type="file"
              accept=".csv,.json"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
              className="mt-1.5 block w-full text-xs text-slate-600 file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-emerald-500/15 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-emerald-600 dark:text-slate-300 dark:file:text-emerald-400"
            />
          </div>

          <div className="border-t border-slate-200 pt-3 dark:border-slate-800">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                  Or paste raw text:
                </span>
                {(["csv", "json"] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => setFormat(fmt)}
                    className={`cursor-pointer rounded px-2.5 py-1 text-xs font-semibold uppercase ${
                      format === fmt
                        ? "bg-emerald-500/20 text-emerald-600 dark:text-emerald-400"
                        : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                    }`}
                  >
                    {fmt}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => {
                  setFormat("csv");
                  setSelectedFile(null);
                  setRawText(SAMPLE_CSV);
                }}
                className="cursor-pointer text-xs font-medium text-sky-600 hover:underline dark:text-sky-400"
              >
                Load sample CSV
              </button>
            </div>
            <textarea
              rows={6}
              value={rawText}
              onChange={(e) => {
                setSelectedFile(null);
                setRawText(e.target.value);
              }}
              placeholder="Paste CSV rows with header or JSON array..."
              className="mt-2 w-full rounded-lg border border-slate-200 bg-slate-50 p-3 font-numeric text-xs text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
            />
          </div>

          {error && (
            <div className="flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {result && (
            <div className="space-y-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-300">
              <div className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>
                  Imported ({result.format.toUpperCase()}): {result.created_count} created,{" "}
                  {result.updated_count} updated, {result.error_count} rejected
                </span>
              </div>
              {result.errors.length > 0 && (
                <ul className="list-disc pl-5 text-[11px] text-amber-600 dark:text-amber-300">
                  {result.errors.slice(0, 5).map((err) => (
                    <li key={err.row}>
                      Row {err.row}: {err.error}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="cursor-pointer rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
            >
              <Upload className="h-3.5 w-3.5" />
              <span>{submitting ? "Importing..." : "Import IPOs"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
