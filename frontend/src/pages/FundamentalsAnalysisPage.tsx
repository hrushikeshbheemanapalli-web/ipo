import React, { useCallback, useEffect, useState } from "react";
import {
  BarChart3,
  CheckCircle2,
  XCircle,
  HelpCircle,
  Edit3,
  FileUp,
  Sliders,
  ShieldCheck,
  Save,
  Sparkles,
} from "lucide-react";
import {
  explainIPOWithAI,
  extractIPOPdf,
  fetchIPOAnalysis,
  fetchIPOFinancials,
  fetchIPOs,
  recomputeIPOAnalysis,
  saveIPOFinancials,
} from "../services/api";
import type {
  AIExplainResponse,
  IPOAnalysisResponse,
  IPOFinancialsResponse,
  IPOItem,
  PDFExtractResponse,
  ScoringWeights,
} from "../types/ipo";
import { StatusBadge } from "../components/StatusBadge";
import { formatISTTimestamp } from "../utils/formatters";

const CATEGORY_LABELS: Record<keyof ScoringWeights, string> = {
  financial_strength: "Financial Strength",
  valuation: "Valuation",
  growth: "Growth",
  governance: "Management & Governance",
  market_demand: "Market Demand (Subscription)",
};

function getClassificationBadge(cls: string): "green" | "blue" | "red" | "amber" {
  if (cls === "Strong research profile") return "green";
  if (cls === "Moderate research profile") return "blue";
  if (cls === "High-risk research profile") return "red";
  return "amber";
}

export const FundamentalsAnalysisPage: React.FC = () => {
  const [ipos, setIpos] = useState<IPOItem[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [financials, setFinancials] = useState<IPOFinancialsResponse | null>(null);
  const [analysis, setAnalysis] = useState<IPOAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Weight customizer state
  const [weights, setWeights] = useState<ScoringWeights>({
    financial_strength: 30,
    valuation: 25,
    growth: 20,
    governance: 15,
    market_demand: 10,
  });
  const [saveAsDefault, setSaveAsDefault] = useState(false);
  const [recomputing, setRecomputing] = useState(false);

  // Manual entry drawer state
  const [editOpen, setEditOpen] = useState(false);
  const [defaultFy, setDefaultFy] = useState("FY25");
  const [defaultSource, setDefaultSource] = useState("Manual RHP Entry");
  const [rawForm, setRawForm] = useState<Record<string, string>>({});
  const [directForm, setDirectForm] = useState<Record<string, string>>({});
  const [savingMetrics, setSavingMetrics] = useState(false);

  // PDF extractor state
  const [pdfResult, setPdfResult] = useState<PDFExtractResponse | null>(null);
  const [pdfLoading, setPdfLoading] = useState(false);

  // Optional AI explanation state
  const [aiResult, setAiResult] = useState<AIExplainResponse | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [compareIpoId, setCompareIpoId] = useState<number | "">("");

  useEffect(() => {
    fetchIPOs({ sort_order: "desc" })
      .then((res) => {
        setIpos(res.items);
        if (res.items.length > 0) {
          setSelectedId(res.items[0].id);
        } else {
          setLoading(false);
        }
      })
      .catch(() => {
        setError("Failed to load IPO list.");
        setLoading(false);
      });
  }, []);

  const loadDetails = useCallback(async (ipoId: number) => {
    setLoading(true);
    setError(null);
    setPdfResult(null);
    setAiResult(null);
    try {
      const [finRes, anaRes] = await Promise.all([
        fetchIPOFinancials(ipoId),
        fetchIPOAnalysis(ipoId),
      ]);
      setFinancials(finRes);
      setAnalysis(anaRes);
      setWeights(anaRes.weights);

      const nextDirect: Record<string, string> = {};
      for (const m of finRes.metrics) {
        if (m.is_text) {
          nextDirect[m.metric_key] = m.text_value ?? "";
        } else if (m.metric_value !== null) {
          nextDirect[m.metric_key] = String(m.metric_value);
        } else {
          nextDirect[m.metric_key] = "";
        }
      }
      setDirectForm(nextDirect);
      setRawForm({});
    } catch {
      setError("Could not load fundamental analysis for selected IPO.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (selectedId !== null) {
      loadDetails(selectedId);
    }
  }, [selectedId, loadDetails]);

  const weightSum =
    weights.financial_strength +
    weights.valuation +
    weights.growth +
    weights.governance +
    weights.market_demand;

  const handleRecompute = async () => {
    if (selectedId === null) return;
    if (Math.abs(weightSum - 100) > 0.01) {
      setError(`Weights must total 100 (currently ${weightSum.toFixed(1)}).`);
      return;
    }
    setRecomputing(true);
    setError(null);
    try {
      const res = await recomputeIPOAnalysis(selectedId, weights, saveAsDefault);
      setAnalysis(res);
    } catch {
      setError("Failed to recompute research score.");
    } finally {
      setRecomputing(false);
    }
  };

  const handleSaveFinancials = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedId === null || !financials) return;
    setSavingMetrics(true);
    setError(null);

    const parsedRaw: Record<string, number | null> = {};
    for (const [k, v] of Object.entries(rawForm)) {
      const trimmed = v.trim();
      if (trimmed !== "" && !Number.isNaN(Number(trimmed))) {
        parsedRaw[k] = Number(trimmed);
      }
    }

    const directMetrics = financials.metrics
      .filter((m) => (directForm[m.metric_key] ?? "").trim() !== "")
      .map((m) => {
        const valStr = directForm[m.metric_key].trim();
        return m.is_text
          ? {
              metric_key: m.metric_key,
              text_value: valStr,
              financial_year: defaultFy,
              source_document: defaultSource,
            }
          : {
              metric_key: m.metric_key,
              metric_value: Number(valStr),
              financial_year: defaultFy,
              source_document: defaultSource,
            };
      });

    try {
      await saveIPOFinancials(selectedId, {
        default_fy: defaultFy,
        default_source: defaultSource,
        raw_inputs: Object.keys(parsedRaw).length > 0 ? parsedRaw : undefined,
        metrics: directMetrics,
      });
      await loadDetails(selectedId);
      setEditOpen(false);
    } catch {
      setError("Failed to save fundamental metrics.");
    } finally {
      setSavingMetrics(false);
    }
  };

  const handlePdfUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || selectedId === null) return;
    setPdfLoading(true);
    setError(null);
    try {
      const res = await extractIPOPdf(selectedId, file);
      setPdfResult(res);
    } catch {
      setError("Failed to scan PDF via PyMuPDF.");
    } finally {
      setPdfLoading(false);
    }
  };

  const handleRunAIExplain = async (
    task: "explain_ratios" | "summarize_documents" | "explain_risks" | "compare_valuations" | "explain_score"
  ) => {
    if (selectedId === null) return;
    setAiLoading(true);
    setError(null);
    try {
      const res = await explainIPOWithAI(
        selectedId,
        task,
        task === "compare_valuations" && compareIpoId !== "" ? Number(compareIpoId) : undefined
      );
      setAiResult(res);
    } catch {
      setError("Could not generate grounded explanation.");
    } finally {
      setAiLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & IPO Selector */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">
            Fundamental Analysis &amp; Explainable Score
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            16 fundamental &amp; governance metrics with zero fabricated defaults and transparent 0–100 scoring.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId ?? ""}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            aria-label="Select IPO to analyze"
            className="w-full cursor-pointer rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#0E1223] dark:text-slate-100 sm:w-auto sm:max-w-xs"
          >
            {ipos.map((ipo) => (
              <option key={ipo.id} value={ipo.id}>
                {ipo.is_demo ? "[DEMO] " : ""}
                {ipo.company_name} ({ipo.board_type})
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => setEditOpen((v) => !v)}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
          >
            <Edit3 className="h-3.5 w-3.5" />
            <span>{editOpen ? "Close Editor" : "Enter / Compute Fundamentals"}</span>
          </button>

          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800">
            <FileUp className="h-3.5 w-3.5" />
            <span>{pdfLoading ? "Scanning PDF..." : "Scan DRHP/RHP PDF"}</span>
            <input
              type="file"
              accept=".pdf"
              onChange={handlePdfUpload}
              className="hidden"
            />
          </label>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
          {error}
        </div>
      )}

      {/* Manual Entry & Derived Calculator Form */}
      {editOpen && financials && (
        <form
          onSubmit={handleSaveFinancials}
          className="space-y-4 rounded-xl border border-emerald-500/30 bg-white p-5 shadow-sm dark:bg-[#0E1223]"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3 dark:border-slate-800">
            <div>
              <h3 className="text-sm font-semibold">
                Enter Statement Inputs or Direct Metrics — {financials.company_name}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Leave unknown fields blank. Blank fields remain &ldquo;Unavailable&rdquo; and are never treated as zero.
              </p>
            </div>
            <div className="flex w-full flex-wrap gap-2 sm:w-auto">
              <input
                type="text"
                value={defaultFy}
                onChange={(e) => setDefaultFy(e.target.value)}
                placeholder="FY25"
                aria-label="Financial Year"
                className="w-24 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
              <input
                type="text"
                value={defaultSource}
                onChange={(e) => setDefaultSource(e.target.value)}
                placeholder="Source document"
                aria-label="Source Document"
                className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F] sm:w-48"
              />
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Option A: Raw Financial Inputs (Auto-computes Growth, Margins, P/E, P/B, ROE, ROCE, D/E, FCF)
            </p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {[
                ["revenue_current_cr", "Revenue Current (₹ Cr)"],
                ["revenue_prev_cr", "Revenue Prev (₹ Cr)"],
                ["pat_current_cr", "PAT Current (₹ Cr)"],
                ["pat_prev_cr", "PAT Prev (₹ Cr)"],
                ["ebitda_cr", "EBITDA (₹ Cr)"],
                ["ebit_cr", "EBIT (₹ Cr)"],
                ["net_worth_cr", "Net Worth / Equity (₹ Cr)"],
                ["total_debt_cr", "Total Debt (₹ Cr)"],
                ["capital_employed_cr", "Capital Employed (₹ Cr)"],
                ["operating_cash_flow_cr", "Operating Cash Flow (₹ Cr)"],
                ["capex_cr", "CapEx (₹ Cr)"],
                ["eps", "EPS (₹)"],
                ["book_value_per_share", "Book Value / Share (₹)"],
              ].map(([key, label]) => (
                <div key={key}>
                  <label className="block text-[11px] text-slate-500 dark:text-slate-400">
                    {label}
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={rawForm[key] ?? ""}
                    onChange={(e) =>
                      setRawForm((prev) => ({ ...prev, [key]: e.target.value }))
                    }
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="border-t border-slate-200 pt-3 dark:border-slate-800">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Option B: Direct Metric &amp; Governance Overrides
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {financials.metrics.map((m) => (
                <div key={m.metric_key}>
                  <label className="block text-[11px] text-slate-500 dark:text-slate-400">
                    {m.metric_label} {m.unit ? `(${m.unit})` : ""}
                  </label>
                  <input
                    type={m.is_text ? "text" : "number"}
                    step="any"
                    value={directForm[m.metric_key] ?? ""}
                    onChange={(e) =>
                      setDirectForm((prev) => ({
                        ...prev,
                        [m.metric_key]: e.target.value,
                      }))
                    }
                    placeholder={m.is_text ? "Disclosed summary..." : "Unavailable"}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                  />
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setEditOpen(false)}
              className="cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingMetrics}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
            >
              <Save className="h-3.5 w-3.5" />
              <span>{savingMetrics ? "Saving & Scoring..." : "Save & Recalculate"}</span>
            </button>
          </div>
        </form>
      )}

      {/* PyMuPDF Extracted Snippets */}
      {pdfResult && (
        <section className="rounded-xl border border-sky-500/30 bg-white p-5 shadow-sm dark:bg-[#0E1223]">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">
              PyMuPDF Document Scan ({pdfResult.pages_scanned}/{pdfResult.total_pages} pages scanned)
            </h3>
            <span className="text-xs text-slate-500 dark:text-slate-400">{pdfResult.note}</span>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {Object.entries(pdfResult.sections).map(([sec, hits]) => (
              <div key={sec} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <p className="text-xs font-semibold uppercase tracking-wider text-sky-500">
                  {sec.replace("_", " ")}
                </p>
                {hits.length === 0 ? (
                  <p className="mt-1 text-xs text-slate-500">No matches in scanned pages.</p>
                ) : (
                  hits.map((h, i) => (
                    <p key={i} className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
                      <span className="font-numeric font-semibold">p.{h.page}:</span> …{h.excerpt}…
                    </p>
                  ))
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 dark:border-slate-800 dark:bg-[#0E1223]">
          Loading fundamental metrics and explainable research score...
        </div>
      ) : (
        analysis &&
        financials && (
          <>
            {/* Score Summary + Category Breakdown + Weight Customizer */}
            <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
              {/* Score Overview Card */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <BarChart3 className="h-4 w-4 text-emerald-500" />
                    Research Score
                  </span>
                  {analysis.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                </div>

                <div className="mt-4 flex items-baseline gap-2">
                  <span className="font-numeric text-4xl font-bold">
                    {analysis.total_score !== null ? analysis.total_score.toFixed(1) : "—"}
                  </span>
                  <span className="font-numeric text-sm text-slate-500">/ 100</span>
                </div>

                <div className="mt-3">
                  <StatusBadge variant={getClassificationBadge(analysis.classification)}>
                    {analysis.classification}
                  </StatusBadge>
                </div>

                <div className="mt-4">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-500 dark:text-slate-400">Evidence Confidence</span>
                    <span className="font-numeric font-semibold">
                      {analysis.confidence_score.toFixed(1)}%
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                    <div
                      className={`h-full rounded-full ${
                        analysis.confidence_score >= 60
                          ? "bg-emerald-500"
                          : analysis.confidence_score >= 35
                            ? "bg-amber-500"
                            : "bg-rose-500"
                      }`}
                      style={{ width: `${Math.min(100, analysis.confidence_score)}%` }}
                    />
                  </div>
                </div>

                <p className="mt-4 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  {analysis.explanation}
                </p>

                <div className="mt-4 flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-[11px] text-slate-500 dark:border-slate-800 dark:bg-[#1A1E2F] dark:text-slate-400">
                  <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                  <span>{analysis.disclaimer}</span>
                </div>
              </div>

              {/* Category Scores + Custom Weights */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223] xl:col-span-2">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sliders className="h-4 w-4 text-sky-500" />
                    <h3 className="text-sm font-semibold">Category Scores &amp; Configurable Weights</h3>
                  </div>
                  <span className="font-numeric text-xs text-slate-500 dark:text-slate-400">
                    Weight Sum: {weightSum.toFixed(0)} / 100
                  </span>
                </div>

                <div className="space-y-3">
                  {(Object.keys(CATEGORY_LABELS) as Array<keyof ScoringWeights>).map((key) => {
                    const cat = analysis.category_scores[key];
                    const pct =
                      cat && cat.earned !== null && cat.max > 0
                        ? (cat.earned / cat.max) * 100
                        : 0;
                    return (
                      <div key={key} className="space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <span className="font-medium">{CATEGORY_LABELS[key]}</span>
                          <div className="flex items-center gap-3">
                            <span className="font-numeric text-slate-500 dark:text-slate-400">
                              Score:{" "}
                              <strong className="text-slate-900 dark:text-slate-100">
                                {cat?.earned !== null ? cat.earned.toFixed(1) : "Unavailable"}
                              </strong>{" "}
                              / {cat?.max ?? weights[key]}
                            </span>
                            <label className="flex items-center gap-1 text-[11px] text-slate-500">
                              <span>Wt:</span>
                              <input
                                type="number"
                                min={0}
                                max={100}
                                value={weights[key]}
                                onChange={(e) =>
                                  setWeights((prev) => ({
                                    ...prev,
                                    [key]: Number(e.target.value) || 0,
                                  }))
                                }
                                className="w-14 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                              />
                            </label>
                          </div>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                          <div
                            className="h-full rounded-full bg-sky-500 transition-all"
                            style={{ width: `${Math.min(100, pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                  <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={saveAsDefault}
                      onChange={(e) => setSaveAsDefault(e.target.checked)}
                    />
                    <span>Save custom weights as workspace default</span>
                  </label>
                  <div className="flex items-center gap-3">
                    <span className="text-[11px] text-slate-400">
                      Computed: {formatISTTimestamp(analysis.computed_at)}
                    </span>
                    <button
                      type="button"
                      onClick={handleRecompute}
                      disabled={recomputing}
                      className="cursor-pointer rounded-lg bg-sky-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-60"
                    >
                      {recomputing ? "Recomputing..." : "Recompute Score"}
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Explainability Factors: Positive / Negative / Missing */}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#0E1223]">
                <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  Positive Factors ({analysis.positive_factors.length})
                </h3>
                <ul className="mt-2.5 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {analysis.positive_factors.length === 0 ? (
                    <li className="text-slate-400">No positive factors recorded yet.</li>
                  ) : (
                    analysis.positive_factors.map((f, idx) => <li key={idx}>• {f}</li>)
                  )}
                </ul>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#0E1223]">
                <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400">
                  <XCircle className="h-4 w-4" />
                  Risk / Negative Factors ({analysis.negative_factors.length})
                </h3>
                <ul className="mt-2.5 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {analysis.negative_factors.length === 0 ? (
                    <li className="text-slate-400">No negative factors flagged from available data.</li>
                  ) : (
                    analysis.negative_factors.map((f, idx) => <li key={idx}>• {f}</li>)
                  )}
                </ul>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-[#0E1223]">
                <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-600 dark:text-amber-400">
                  <HelpCircle className="h-4 w-4" />
                  Missing Evidence ({analysis.missing_data.length})
                </h3>
                <ul className="mt-2.5 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {analysis.missing_data.length === 0 ? (
                    <li className="text-emerald-500">All 14 scoring indicators populated.</li>
                  ) : (
                    analysis.missing_data.map((m, idx) => <li key={idx}>• {m}</li>)
                  )}
                </ul>
              </div>
            </div>

            {/* Grounded AI / Offline Research Explanation Panel */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-emerald-500" />
                  <h3 className="text-sm font-semibold">
                    Research Explanation Assistant (Optional Gemini + Offline Grounded Mode)
                  </h3>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => handleRunAIExplain("explain_score")}
                    className="cursor-pointer rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    Explain Score
                  </button>
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => handleRunAIExplain("explain_ratios")}
                    className="cursor-pointer rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    Explain Ratios
                  </button>
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => handleRunAIExplain("explain_risks")}
                    className="cursor-pointer rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    Explain Risks
                  </button>
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => handleRunAIExplain("summarize_documents")}
                    className="cursor-pointer rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    Summarize Docs
                  </button>
                  <select
                    value={compareIpoId}
                    onChange={(e) => setCompareIpoId(e.target.value ? Number(e.target.value) : "")}
                    aria-label="Select comparison IPO"
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                  >
                    <option value="">Compare with...</option>
                    {ipos
                      .filter((x) => x.id !== selectedId)
                      .map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.company_name}
                        </option>
                      ))}
                  </select>
                  <button
                    type="button"
                    disabled={aiLoading || compareIpoId === ""}
                    onClick={() => handleRunAIExplain("compare_valuations")}
                    className="cursor-pointer rounded-lg bg-sky-500 px-2.5 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
                  >
                    Compare
                  </button>
                </div>
              </div>

              {aiLoading && (
                <p className="mt-4 text-xs text-slate-500">Generating grounded explanation...</p>
              )}

              {aiResult && !aiLoading && (
                <div className="mt-4 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs dark:border-slate-800 dark:bg-[#1A1E2F]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <StatusBadge variant={aiResult.gemini_used ? "green" : "blue"}>
                      {aiResult.gemini_used ? "Gemini AI (Grounded)" : "Offline Deterministic Mode"}
                    </StatusBadge>
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">{aiResult.note}</span>
                  </div>

                  {aiResult.ai_narrative && (
                    <div className="whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3 leading-relaxed dark:border-slate-700 dark:bg-[#0E1223]">
                      {aiResult.ai_narrative}
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div>
                      <p className="font-semibold text-emerald-600 dark:text-emerald-400">
                        Verified Source Facts
                      </p>
                      <ul className="mt-1 space-y-1 text-slate-700 dark:text-slate-300">
                        {aiResult.source_facts.map((f, i) => (
                          <li key={i}>• {f}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <p className="font-semibold text-sky-600 dark:text-sky-400">
                        Interpretations &amp; Citations
                      </p>
                      <ul className="mt-1 space-y-1 text-slate-700 dark:text-slate-300">
                        {aiResult.interpretations.map((f, i) => (
                          <li key={i}>• {f}</li>
                        ))}
                      </ul>
                      <p className="mt-2 text-[11px] text-slate-500">
                        Citations: {aiResult.citations.join(" | ")}
                      </p>
                    </div>
                  </div>

                  {aiResult.missing_information.length > 0 && (
                    <p className="text-[11px] text-amber-600 dark:text-amber-300">
                      Missing Information: {aiResult.missing_information.join(", ")}
                    </p>
                  )}
                </div>
              )}
            </section>

            {/* 16-Metric Fundamental Table */}
            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
              <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
                <h3 className="text-sm font-semibold">
                  Fundamental &amp; Governance Metrics ({financials.available_count}/{financials.total_metrics} available)
                </h3>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Unavailable metrics are never treated as 0
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-[#1A1E2F]/60 dark:text-slate-400">
                    <tr>
                      <th className="px-4 py-3 font-medium">Metric</th>
                      <th className="px-4 py-3 font-medium text-right">Value</th>
                      <th className="px-4 py-3 font-medium">Financial Year</th>
                      <th className="px-4 py-3 font-medium">Source Document</th>
                      <th className="px-4 py-3 font-medium">Formula / Basis</th>
                      <th className="px-4 py-3 font-medium">Availability</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {financials.metrics.map((m) => (
                      <tr key={m.metric_key}>
                        <td className="px-4 py-3 font-medium text-slate-900 dark:text-slate-100">
                          {m.metric_label}
                        </td>
                        <td className="px-4 py-3 text-right font-numeric">
                          {m.is_text ? (
                            <span className="font-sans text-xs">
                              {m.text_value ?? "Unavailable"}
                            </span>
                          ) : m.metric_value !== null ? (
                            `${m.unit === "₹" || m.unit === "₹ Cr" ? "₹" : ""}${m.metric_value.toFixed(2)}${
                              m.unit === "%" || m.unit === "x"
                                ? m.unit
                                : m.unit === "₹ Cr"
                                  ? " Cr"
                                  : ""
                            }`
                          ) : (
                            <span className="text-slate-400">Unavailable</span>
                          )}
                        </td>
                        <td className="px-4 py-3 font-numeric text-slate-600 dark:text-slate-300">
                          {m.financial_year}
                        </td>
                        <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                          {m.source_document}
                        </td>
                        <td className="px-4 py-3 text-[11px] text-slate-500 dark:text-slate-400">
                          {m.formula}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge
                            variant={
                              m.availability_status === "unavailable"
                                ? "amber"
                                : m.availability_status === "computed"
                                  ? "blue"
                                  : "green"
                            }
                          >
                            {m.availability_status}
                          </StatusBadge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )
      )}
    </div>
  );
};
