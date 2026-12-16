import React, { useEffect, useState } from "react";
import { Save, ShieldCheck, Bell } from "lucide-react";
import { fetchHealth, fetchSettings, testTelegramAlert, updateSettings } from "../services/api";
import type { HealthStatus, UserSettings } from "../types/ipo";
import { formatINR, formatISTTimestamp } from "../utils/formatters";
import { StatusBadge } from "../components/StatusBadge";
import type { ThemeMode } from "../hooks/useTheme";

interface SettingsPageProps {
  theme: ThemeMode;
  onSetTheme: (theme: ThemeMode) => void;
  onSettingsUpdated: () => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({
  theme,
  onSetTheme,
  onSettingsUpdated,
}) => {
  const [settings, setSettings] = useState<UserSettings | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [virtualCapital, setVirtualCapital] = useState("5000");
  const [telegramEnabled, setTelegramEnabled] = useState(false);
  const [telegramResult, setTelegramResult] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([fetchSettings(), fetchHealth()])
      .then(([res, h]) => {
        setSettings(res);
        setHealth(h);
        setVirtualCapital(String(res.virtual_capital));
        setTelegramEnabled(res.telegram_notifications_enabled);
      })
      .catch(() => setError("Unable to load settings from backend."));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const parsedCap = Number(virtualCapital);
      if (Number.isNaN(parsedCap) || parsedCap < 100) {
        setError("Virtual capital must be at least ₹100.");
        setSaving(false);
        return;
      }
      const updated = await updateSettings({
        virtual_capital: parsedCap,
        theme,
        telegram_notifications_enabled: telegramEnabled,
      });
      setSettings(updated);
      setMessage(`Settings saved. Virtual capital updated to ${formatINR(updated.virtual_capital)}.`);
      onSettingsUpdated();
    } catch {
      setError("Failed to update settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h2 className="text-xl font-bold tracking-tight">Simulator &amp; Workspace Settings</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure virtual paper capital and appearance. No personal financial credentials are ever stored.
        </p>
      </div>

      <form
        onSubmit={handleSave}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]"
      >
        <div>
          <label
            htmlFor="virtual-capital"
            className="block text-sm font-medium text-slate-700 dark:text-slate-200"
          >
            Virtual Paper Capital (INR ₹)
          </label>
          <input
            id="virtual-capital"
            type="number"
            min={100}
            step={100}
            value={virtualCapital}
            onChange={(e) => setVirtualCapital(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-numeric text-sm text-slate-900 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-100"
          />
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Default is ₹5,000.00. Used exclusively for simulated paper IPO applications.
          </p>
        </div>

        <div>
          <span className="block text-sm font-medium text-slate-700 dark:text-slate-200">
            Dashboard Theme
          </span>
          <div className="mt-2 flex gap-3">
            {(["dark", "light"] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => onSetTheme(mode)}
                className={`cursor-pointer rounded-lg border px-4 py-2 text-xs font-semibold capitalize ${
                  theme === mode
                    ? "border-emerald-500 bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                    : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300"
                }`}
              >
                {mode} Mode
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
            <input
              type="checkbox"
              checked={telegramEnabled}
              onChange={(e) => setTelegramEnabled(e.target.checked)}
            />
            <span>Enable Optional Telegram Notifications</span>
          </label>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Requires <code className="font-numeric">TELEGRAM_BOT_TOKEN</code> &amp;{" "}
            <code className="font-numeric">TELEGRAM_CHAT_ID</code> in <code className="font-numeric">backend/.env</code>. The app works normally without Telegram.
          </p>
        </div>

        {message && (
          <p className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-600 dark:text-emerald-400">
            {message}
          </p>
        )}
        {error && (
          <p className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500">
            {error}
          </p>
        )}

        <div className="flex items-center justify-between border-t border-slate-200 pt-4 dark:border-slate-800">
          <span className="text-xs text-slate-500 dark:text-slate-400">
            {settings ? `Updated: ${formatISTTimestamp(settings.updated_at)}` : ""}
          </span>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving..." : "Save Settings"}</span>
          </button>
        </div>
      </form>

      <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 text-xs dark:border-slate-800 dark:bg-[#0E1223]">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <Bell className="h-4 w-4 text-sky-500" />
            <span>Optional Integrations Status (Server-Side .env Only)</span>
          </div>
          <button
            type="button"
            onClick={async () => {
              const res = await testTelegramAlert();
              setTelegramResult(res.reason);
            }}
            className="cursor-pointer rounded-lg border border-slate-200 px-3 py-1.5 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            Test Telegram Alert
          </button>
        </div>
        <div className="flex flex-wrap gap-3">
          <StatusBadge variant={health?.telegram_configured ? "green" : "neutral"}>
            Telegram Token: {health?.telegram_configured ? "Configured" : "Not Configured (Optional)"}
          </StatusBadge>
          <StatusBadge variant={health?.gemini_configured ? "green" : "neutral"}>
            Gemini API Key: {health?.gemini_configured ? "Configured" : "Offline Deterministic Mode"}
          </StatusBadge>
        </div>
        {telegramResult && (
          <p className="text-slate-600 dark:text-slate-300">Telegram Test Result: {telegramResult}</p>
        )}
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-[#0E1223] dark:text-slate-300">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" aria-hidden="true" />
        <div>
          <p className="font-semibold">Privacy &amp; Security Guarantee</p>
          <p className="mt-0.5">
            IPO Intelligence never requests or stores PAN, bank account numbers, UPI PINs, demat credentials, or broker passwords. Optional Gemini &amp; Telegram tokens remain strictly server-side in <code className="font-numeric">.env</code>.
          </p>
        </div>
      </div>
    </div>
  );
};
