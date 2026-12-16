import React, { useCallback, useEffect, useState } from "react";
import {
  Briefcase,
  Wallet,
  Play,
  RotateCcw,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ShieldAlert,
  ArrowRightLeft,
} from "lucide-react";
import {
  cancelPaperApplication,
  exitPaperApplication,
  fetchIPOs,
  fetchPaperApplications,
  fetchPaperPortfolio,
  initializePaperCapital,
  processPaperAllotment,
  submitPaperApplication,
} from "../services/api";
import type { IPOItem, PaperApplicationRow, PaperPortfolioResponse } from "../types/ipo";
import { StatCard } from "../components/StatCard";
import { StatusBadge } from "../components/StatusBadge";
import { formatINR, formatISTTimestamp } from "../utils/formatters";

interface PaperTradingPageProps {
  onPortfolioUpdated: () => void;
}

export const PaperTradingPage: React.FC<PaperTradingPageProps> = ({ onPortfolioUpdated }) => {
  const [portfolio, setPortfolio] = useState<PaperPortfolioResponse | null>(null);
  const [applications, setApplications] = useState<PaperApplicationRow[]>([]);
  const [ipos, setIpos] = useState<IPOItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Engine startup capital text box
  const [engineStarted, setEngineStarted] = useState<boolean>(() => {
    return sessionStorage.getItem("ipo_paper_engine_started") === "1";
  });
  const [capitalInput, setCapitalInput] = useState("5000");
  const [initializingCap, setInitializingCap] = useState(false);

  // Application form state
  const [selectedIpoId, setSelectedIpoId] = useState<number | "">("");
  const [category, setCategory] = useState<"RETAIL" | "sNII" | "bNII">("RETAIL");
  const [lots, setLots] = useState("1");
  const [bidPrice, setBidPrice] = useState("");
  const [simMode, setSimMode] = useState<"MANUAL" | "HISTORICAL_REPLAY" | "HYPOTHETICAL_SIMULATION">("MANUAL");
  const [submittingApp, setSubmittingApp] = useState(false);

  // Allotment modal state
  const [allotTarget, setAllotTarget] = useState<PaperApplicationRow | null>(null);
  const [allotMode, setAllotMode] = useState<"MANUAL" | "HISTORICAL_REPLAY" | "HYPOTHETICAL_SIMULATION">("MANUAL");
  const [allotStatus, setAllotStatus] = useState<"ALLOTTED" | "PARTIAL" | "NOT_ALLOTTED">("ALLOTTED");
  const [allottedLots, setAllottedLots] = useState("1");
  const [assumedProb, setAssumedProb] = useState("0.25");
  const [processingAllot, setProcessingAllot] = useState(false);

  // Exit modal state
  const [exitTarget, setExitTarget] = useState<PaperApplicationRow | null>(null);
  const [exitPriceInput, setExitPriceInput] = useState("");
  const [processingExit, setProcessingExit] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [portRes, appsRes, iposRes] = await Promise.all([
        fetchPaperPortfolio(),
        fetchPaperApplications(),
        fetchIPOs({ sort_order: "desc" }),
      ]);
      setPortfolio(portRes);
      setCapitalInput(String(portRes.initial_virtual_capital));
      setApplications(appsRes);
      const eligible = iposRes.items.filter((i) => i.lot_size && (i.issue_price || i.price_band_max));
      setIpos(eligible);
      if (selectedIpoId === "" && eligible.length > 0) {
        const first = eligible[0];
        setSelectedIpoId(first.id);
        setBidPrice(String(first.issue_price ?? first.price_band_max ?? ""));
        setSimMode(first.status === "LISTED" ? "HISTORICAL_REPLAY" : "MANUAL");
      }
    } catch {
      setError("Could not load Paper Trading Simulator state.");
    } finally {
      setLoading(false);
    }
  }, [selectedIpoId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleStartOrSetCapital = async (resetPortfolio: boolean) => {
    setError(null);
    setNotice(null);
    const val = Number(capitalInput);
    if (Number.isNaN(val) || val < 100) {
      setError("Please enter a valid virtual capital amount (minimum ₹100).");
      return;
    }
    setInitializingCap(true);
    try {
      const updated = await initializePaperCapital(val, resetPortfolio);
      setPortfolio(updated);
      sessionStorage.setItem("ipo_paper_engine_started", "1");
      setEngineStarted(true);
      setNotice(
        resetPortfolio
          ? `Paper Trading portfolio reset with ${formatINR(updated.initial_virtual_capital)} virtual capital.`
          : `Paper Trading engine started with ${formatINR(updated.initial_virtual_capital)} virtual capital.`
      );
      if (resetPortfolio) {
        await loadAll();
      }
      onPortfolioUpdated();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? "Failed to configure virtual capital.");
    } finally {
      setInitializingCap(false);
    }
  };

  const selectedIpo = ipos.find((i) => i.id === selectedIpoId) ?? null;
  const parsedLots = Math.max(1, Number(lots) || 1);
  const parsedPrice = Number(bidPrice) || 0;
  const previewShares = selectedIpo?.lot_size ? parsedLots * selectedIpo.lot_size : 0;
  const previewAmount = Math.round(previewShares * parsedPrice * 100) / 100;

  const handleSubmitApp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedIpo) return;
    setSubmittingApp(true);
    setError(null);
    setNotice(null);
    try {
      await submitPaperApplication({
        ipo_id: selectedIpo.id,
        category,
        lots_applied: parsedLots,
        bid_price: parsedPrice > 0 ? parsedPrice : undefined,
        simulation_mode: simMode,
      });
      setNotice(
        `Simulated paper application submitted for ${selectedIpo.company_name} (${parsedLots} lot / ${previewShares} shares, blocked ${formatINR(previewAmount)}).`
      );
      await loadAll();
      onPortfolioUpdated();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? "Failed to submit paper application.");
    } finally {
      setSubmittingApp(false);
    }
  };

  const handleProcessAllotment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!allotTarget) return;
    setProcessingAllot(true);
    setError(null);
    try {
      const res = await processPaperAllotment({
        application_id: allotTarget.id,
        mode: allotMode,
        manual_status: allotMode !== "HYPOTHETICAL_SIMULATION" ? allotStatus : undefined,
        allotted_lots: allotStatus === "PARTIAL" ? Number(allottedLots) || 1 : undefined,
        assumed_probability:
          allotMode === "HYPOTHETICAL_SIMULATION" ? Number(assumedProb) || undefined : undefined,
      });
      setNotice(`${res.allotment_status} — ${res.disclosure_note}`);
      setAllotTarget(null);
      await loadAll();
      onPortfolioUpdated();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? "Failed to process allotment.");
    } finally {
      setProcessingAllot(false);
    }
  };

  const handleExitPosition = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!exitTarget) return;
    setProcessingExit(true);
    setError(null);
    try {
      const res = await exitPaperApplication(
        exitTarget.id,
        exitPriceInput.trim() !== "" ? Number(exitPriceInput) : undefined
      );
      setNotice(
        `Paper exit settled for ${res.company_name}: Gross P&L ${formatINR(res.gross_pnl)} | Est. Net P&L ${formatINR(res.estimated_net_pnl)}.`
      );
      setExitTarget(null);
      await loadAll();
      onPortfolioUpdated();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail ?? "Failed to settle exit.");
    } finally {
      setProcessingExit(false);
    }
  };

  const handleCancelApp = async (appId: number) => {
    setError(null);
    try {
      await cancelPaperApplication(appId);
      setNotice(`Application #${appId} cancelled and virtual capital refunded.`);
      await loadAll();
      onPortfolioUpdated();
    } catch {
      setError("Could not cancel application.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight">Paper Trading &amp; Allotment Simulator</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Virtual IPO applications, lot/category validation, and 3-mode allotment outcomes.
          </p>
        </div>
        <StatusBadge variant="amber">PAPER TRADING ONLY • NO REAL ORDERS</StatusBadge>
      </div>

      {/* Virtual Capital Engine Starter Text Box */}
      <section className="rounded-xl border border-emerald-500/40 bg-white p-5 shadow-sm dark:bg-[#0E1223]">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-sm font-semibold text-emerald-600 dark:text-emerald-400">
              <Wallet className="h-4 w-4" />
              <span>
                {engineStarted
                  ? "Virtual Paper Capital Configuration"
                  : "Step 1: Enter Your Starting Virtual Capital (₹) to Start the Engine"}
              </span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Default is ₹5,000. Enter any virtual amount in the text box (e.g. ₹15,000 for 1 Mainboard retail lot or ₹2,00,000+ for NII/SME simulation).
            </p>
          </div>

          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label
                htmlFor="engine-capital-input"
                className="block text-[11px] font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400"
              >
                Virtual Capital (INR ₹)
              </label>
              <input
                id="engine-capital-input"
                type="text"
                inputMode="decimal"
                value={capitalInput}
                onChange={(e) => setCapitalInput(e.target.value)}
                placeholder="5000"
                className="mt-1 w-44 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 font-numeric text-sm font-semibold text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
              />
            </div>

            <button
              type="button"
              disabled={initializingCap}
              onClick={() => handleStartOrSetCapital(false)}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" />
              <span>{engineStarted ? "Update Capital" : "Start Paper Engine"}</span>
            </button>

            <button
              type="button"
              disabled={initializingCap}
              onClick={() => handleStartOrSetCapital(true)}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Reset Portfolio</span>
            </button>
          </div>
        </div>
      </section>

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-500">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-700 dark:text-emerald-300">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {loading && !portfolio ? (
        <p className="py-8 text-center text-sm text-slate-500">Loading virtual portfolio...</p>
      ) : (
        portfolio && (
          <>
            {/* Portfolio KPIs */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard
                label="Available Virtual Capital"
                value={formatINR(portfolio.available_capital)}
                subtext={`Initial: ${formatINR(portfolio.initial_virtual_capital)}`}
                icon={Wallet}
              />
              <StatCard
                label="Blocked / Allocated"
                value={formatINR(portfolio.allocated_capital)}
                subtext={`${portfolio.open_holdings.length} allotted holding(s)`}
                icon={Briefcase}
              />
              <StatCard
                label="Portfolio Value (Simulated)"
                value={formatINR(portfolio.portfolio_value)}
                subtext="Virtual simulation only"
                icon={ArrowRightLeft}
              />
              <StatCard
                label="Simulated Net P&L"
                value={formatINR(portfolio.total_simulated_pnl)}
                subtext={`Realized: ${formatINR(portfolio.realized_pnl)} | Unrealized: ${formatINR(portfolio.unrealized_pnl)}`}
                icon={ShieldAlert}
                tone={
                  portfolio.total_simulated_pnl > 0
                    ? "positive"
                    : portfolio.total_simulated_pnl < 0
                      ? "negative"
                      : "default"
                }
              />
            </div>

            {!engineStarted ? (
              <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-5 text-xs text-amber-800 dark:text-amber-300">
                Enter your starting virtual capital in the text box above and click <strong>Start Paper Engine</strong> to begin placing simulated IPO applications.
              </div>
            ) : (
              <>
                {/* Create Paper Application Form */}
                <form
                  onSubmit={handleSubmitApp}
                  className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
                    <h3 className="text-sm font-semibold">New Simulated IPO Application</h3>
                    <span className="text-xs text-slate-500 dark:text-slate-400">
                      Never assumes automatic allotment • Enforces Indian lot &amp; category rules
                    </span>
                  </div>

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-5">
                    <div className="lg:col-span-2">
                      <label className="block text-[11px] text-slate-500">Select IPO</label>
                      <select
                        value={selectedIpoId}
                        onChange={(e) => {
                          const id = Number(e.target.value);
                          setSelectedIpoId(id);
                          const found = ipos.find((x) => x.id === id);
                          if (found) {
                            setBidPrice(String(found.issue_price ?? found.price_band_max ?? ""));
                            setSimMode(found.status === "LISTED" ? "HISTORICAL_REPLAY" : "MANUAL");
                          }
                        }}
                        className="mt-1 w-full cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                      >
                        {ipos.map((ipo) => (
                          <option key={ipo.id} value={ipo.id}>
                            {ipo.is_demo ? "[DEMO] " : ""}
                            {ipo.company_name} ({ipo.status} • Lot {ipo.lot_size})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label className="block text-[11px] text-slate-500">Simulation Mode</label>
                      <select
                        value={simMode}
                        onChange={(e) =>
                          setSimMode(
                            e.target.value as "MANUAL" | "HISTORICAL_REPLAY" | "HYPOTHETICAL_SIMULATION"
                          )
                        }
                        className="mt-1 w-full cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                      >
                        <option value="MANUAL">Manual Allotment</option>
                        <option value="HISTORICAL_REPLAY">Historical Replay</option>
                        <option value="HYPOTHETICAL_SIMULATION">Hypothetical Simulation</option>
                      </select>
                    </div>

                    <div>
                      <label className="block text-[11px] text-slate-500">Category</label>
                      <select
                        value={category}
                        onChange={(e) => setCategory(e.target.value as "RETAIL" | "sNII" | "bNII")}
                        className="mt-1 w-full cursor-pointer rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                      >
                        <option value="RETAIL">Retail (≤ ₹2L)</option>
                        <option value="sNII">sNII (₹2L – ₹10L)</option>
                        <option value="bNII">bNII (&gt; ₹10L)</option>
                      </select>
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="block text-[11px] text-slate-500">Lots</label>
                        <input
                          type="number"
                          min={1}
                          value={lots}
                          onChange={(e) => setLots(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-500">Bid Price (₹)</label>
                        <input
                          type="number"
                          step="0.05"
                          value={bidPrice}
                          onChange={(e) => setBidPrice(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-2 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                        />
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-slate-50 px-4 py-3 text-xs dark:bg-[#1A1E2F]">
                    <div className="flex flex-wrap gap-4 font-numeric">
                      <span>Shares: <strong>{previewShares}</strong></span>
                      <span>Amount Blocked: <strong>{formatINR(previewAmount)}</strong></span>
                      <span
                        className={
                          previewAmount > portfolio.available_capital
                            ? "text-rose-500 font-semibold"
                            : "text-emerald-600 dark:text-emerald-400"
                        }
                      >
                        {previewAmount > portfolio.available_capital
                          ? `Shortfall: ${formatINR(previewAmount - portfolio.available_capital)}`
                          : `Remaining: ${formatINR(portfolio.available_capital - previewAmount)}`}
                      </span>
                    </div>

                    <button
                      type="submit"
                      disabled={submittingApp || !selectedIpo}
                      className="cursor-pointer rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
                    >
                      {submittingApp ? "Submitting..." : "Submit Paper Application"}
                    </button>
                  </div>
                </form>

                {/* Application History Table */}
                <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
                  <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
                    <h3 className="text-sm font-semibold">
                      Paper Applications &amp; Allotment History ({applications.length})
                    </h3>
                    <span className="text-[11px] text-slate-500 dark:text-slate-400">
                      {portfolio.cost_disclosure}
                    </span>
                  </div>

                  {applications.length === 0 ? (
                    <p className="p-8 text-center text-xs text-slate-500">
                      No paper applications submitted yet.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-[#1A1E2F]/60 dark:text-slate-400">
                          <tr>
                            <th className="px-4 py-3 font-medium">Company</th>
                            <th className="px-4 py-3 font-medium">Mode / Cat</th>
                            <th className="px-4 py-3 font-medium text-right">Applied</th>
                            <th className="px-4 py-3 font-medium text-right">Allotted</th>
                            <th className="px-4 py-3 font-medium text-right">Listing Val</th>
                            <th className="px-4 py-3 font-medium text-right">Gross / Net P&amp;L</th>
                            <th className="px-4 py-3 font-medium">Status</th>
                            <th className="px-4 py-3 font-medium text-right">Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                          {applications.map((app) => (
                            <tr key={app.id}>
                              <td className="px-4 py-3">
                                <div className="flex items-center gap-1.5 font-medium">
                                  <span>{app.company_name}</span>
                                  {app.is_demo && <StatusBadge variant="demo">DEMO</StatusBadge>}
                                </div>
                                <p className="font-numeric text-[11px] text-slate-500">
                                  {formatISTTimestamp(app.application_date)}
                                </p>
                              </td>
                              <td className="px-4 py-3">
                                <div className="font-medium">{app.category}</div>
                                <div className="text-[11px] text-slate-500">{app.simulation_mode}</div>
                              </td>
                              <td className="px-4 py-3 text-right font-numeric">
                                <div>{formatINR(app.amount_blocked)}</div>
                                <div className="text-[11px] text-slate-500">
                                  {app.lots_applied} lot ({app.shares_applied} sh @ ₹{app.bid_price})
                                </div>
                              </td>
                              <td className="px-4 py-3 text-right font-numeric">
                                {app.allotment ? (
                                  <>
                                    <div>{app.allotment.allotted_shares} sh</div>
                                    <div className="text-[11px] text-slate-500">
                                      Refund: {formatINR(app.allotment.refund_amount)}
                                    </div>
                                  </>
                                ) : (
                                  <span className="text-slate-400">Pending</span>
                                )}
                              </td>
                              <td className="px-4 py-3 text-right font-numeric">
                                {app.hypothetical_listing_value !== null
                                  ? formatINR(app.hypothetical_listing_value)
                                  : "Unavailable"}
                              </td>
                              <td className="px-4 py-3 text-right font-numeric">
                                {app.exit_summary ? (
                                  <>
                                    <div>Gross: {formatINR(app.exit_summary.gross_pnl)}</div>
                                    <div
                                      className={
                                        app.exit_summary.estimated_net_pnl >= 0
                                          ? "text-emerald-600 dark:text-emerald-400 font-semibold"
                                          : "text-rose-500 font-semibold"
                                      }
                                    >
                                      Net: {formatINR(app.exit_summary.estimated_net_pnl)}
                                    </div>
                                  </>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-4 py-3">
                                <StatusBadge
                                  variant={
                                    app.status === "ALLOTTED" || app.status === "EXITED"
                                      ? "green"
                                      : app.status === "NOT_ALLOTTED" || app.status === "CANCELLED"
                                        ? "red"
                                        : "amber"
                                  }
                                >
                                  {app.status}
                                </StatusBadge>
                              </td>
                              <td className="px-4 py-3 text-right space-x-1.5 whitespace-nowrap">
                                {app.status === "SUBMITTED" && (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setAllotTarget(app);
                                        setAllotMode(
                                          app.simulation_mode as
                                            | "MANUAL"
                                            | "HISTORICAL_REPLAY"
                                            | "HYPOTHETICAL_SIMULATION"
                                        );
                                      }}
                                      className="cursor-pointer rounded bg-sky-500 px-2.5 py-1 text-[11px] font-semibold text-slate-950 hover:bg-sky-400"
                                    >
                                      Allotment
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleCancelApp(app.id)}
                                      className="cursor-pointer rounded border border-slate-300 px-2 py-1 text-[11px] dark:border-slate-700"
                                    >
                                      Cancel
                                    </button>
                                  </>
                                )}
                                {(app.status === "ALLOTTED" || app.status === "PARTIAL") && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setExitTarget(app);
                                      setExitPriceInput(
                                        app.listing_open_price
                                          ? String(app.listing_open_price)
                                          : String(app.bid_price)
                                      );
                                    }}
                                    className="cursor-pointer rounded bg-emerald-500 px-2.5 py-1 text-[11px] font-semibold text-slate-950 hover:bg-emerald-400"
                                  >
                                    Exit / Sell
                                  </button>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </section>
              </>
            )}
          </>
        )
      )}

      {/* Allotment Modal */}
      {allotTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleProcessAllotment}
            className="w-full max-w-md space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-[#0E1223]"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold">Process Allotment — {allotTarget.company_name}</h3>
              <button
                type="button"
                onClick={() => setAllotTarget(null)}
                className="cursor-pointer text-slate-400 hover:text-slate-200"
              >
                <XCircle className="h-5 w-5" />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium">Allotment Mode</label>
              <select
                value={allotMode}
                onChange={(e) =>
                  setAllotMode(
                    e.target.value as "MANUAL" | "HISTORICAL_REPLAY" | "HYPOTHETICAL_SIMULATION"
                  )
                }
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
              >
                <option value="MANUAL">Manual Allotment (Published Registrar Result)</option>
                <option value="HISTORICAL_REPLAY">Historical Replay</option>
                <option value="HYPOTHETICAL_SIMULATION">Hypothetical Probabilistic Simulation</option>
              </select>
            </div>

            {allotMode !== "HYPOTHETICAL_SIMULATION" ? (
              <>
                <div>
                  <label className="block text-xs font-medium">Outcome</label>
                  <select
                    value={allotStatus}
                    onChange={(e) =>
                      setAllotStatus(e.target.value as "ALLOTTED" | "PARTIAL" | "NOT_ALLOTTED")
                    }
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                  >
                    <option value="ALLOTTED">Allotted (Full)</option>
                    <option value="PARTIAL">Partial Allotment</option>
                    <option value="NOT_ALLOTTED">Not Allotted (Full Refund)</option>
                  </select>
                </div>
                {allotStatus === "PARTIAL" && (
                  <div>
                    <label className="block text-xs font-medium">
                      Allotted Lots (max {allotTarget.lots_applied - 1})
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={Math.max(1, allotTarget.lots_applied - 1)}
                      value={allottedLots}
                      onChange={(e) => setAllottedLots(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                    />
                  </div>
                )}
              </>
            ) : (
              <div>
                <label className="block text-xs font-medium">
                  Assumed Allotment Probability (0.01 – 1.00)
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  max="1"
                  value={assumedProb}
                  onChange={(e) => setAssumedProb(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-numeric text-xs dark:border-slate-700 dark:bg-[#1A1E2F]"
                />
                <p className="mt-1 text-[11px] text-amber-500">
                  Simulated probabilistic outcome — explicitly labeled as NOT an actual allotment.
                </p>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setAllotTarget(null)}
                className="cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={processingAllot}
                className="cursor-pointer rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
              >
                {processingAllot ? "Processing..." : "Confirm Allotment"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Exit Modal */}
      {exitTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleExitPosition}
            className="w-full max-w-md space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-[#0E1223]"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold">Simulate Exit — {exitTarget.company_name}</h3>
              <button
                type="button"
                onClick={() => setExitTarget(null)}
                className="cursor-pointer text-slate-400 hover:text-slate-200"
              >
                <XCircle className="h-5 w-5" />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium">Simulated Exit / Listing Price (₹)</label>
              <input
                type="number"
                step="0.05"
                min="0.05"
                value={exitPriceInput}
                onChange={(e) => setExitPriceInput(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-numeric text-sm dark:border-slate-700 dark:bg-[#1A1E2F]"
              />
              <p className="mt-1 text-[11px] text-slate-500">
                Gross P&amp;L and estimated net P&amp;L (after indicative STT, exchange, SEBI &amp; DP fees) are tracked separately.
              </p>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setExitTarget(null)}
                className="cursor-pointer rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={processingExit}
                className="cursor-pointer rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
              >
                {processingExit ? "Settling..." : "Settle Paper Exit"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
