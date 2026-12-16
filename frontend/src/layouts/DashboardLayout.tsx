import React, { useState } from "react";
import {
  LayoutDashboard,
  ListFilter,
  BarChart3,
  Activity,
  Briefcase,
  TrendingUp,
  Settings,
  Sun,
  Moon,
  ShieldAlert,
  Menu,
  X,
} from "lucide-react";
import type { ThemeMode } from "../hooks/useTheme";

export type NavRoute =
  | "dashboard"
  | "tracker"
  | "analysis"
  | "subscriptions"
  | "paper-trading"
  | "performance"
  | "settings";

interface NavItem {
  id: NavRoute;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  phaseBadge?: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "tracker", label: "IPO Tracker", icon: ListFilter },
  { id: "analysis", label: "Fundamentals & Score", icon: BarChart3 },
  { id: "subscriptions", label: "Subscriptions", icon: Activity },
  { id: "paper-trading", label: "Paper Trading", icon: Briefcase },
  { id: "performance", label: "Portfolio Analytics", icon: TrendingUp },
  { id: "settings", label: "Settings", icon: Settings },
];

interface DashboardLayoutProps {
  activeRoute: NavRoute;
  onNavigate: (route: NavRoute) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  serverTimeIST?: string;
  children: React.ReactNode;
}

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  activeRoute,
  onNavigate,
  theme,
  onToggleTheme,
  serverTimeIST,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleNav = (id: NavRoute) => {
    onNavigate(id);
    setMobileMenuOpen(false);
  };

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900 dark:bg-[#020617] dark:text-slate-50 lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-[#0E1223] lg:flex">
        <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500 text-slate-950 font-bold">
            II
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight">IPO INTELLIGENCE</h1>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Research &amp; Paper Simulator
            </p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeRoute === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNav(item.id)}
                className={`flex w-full cursor-pointer items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-emerald-500 ${
                  active
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-[#1A1E2F] dark:hover:text-slate-100"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.phaseBadge && (
                  <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                    {item.phaseBadge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-xs dark:border-slate-800">
          <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-amber-800 dark:text-amber-300">
            <p className="font-semibold">Paper Trading Mode Only</p>
            <p className="mt-1 text-[11px] opacity-90">
              Educational research tool. Never places live IPO bids or real orders.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Persistent Safety & Utility Top Bar */}
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-[#0E1223]/95">
          <div className="flex items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen((v) => !v)}
                aria-label="Toggle navigation menu"
                className="cursor-pointer rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
              >
                {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400 sm:gap-2 sm:px-3 sm:text-xs">
                <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>PAPER TRADING ONLY • INR (₹) • IST</span>
              </div>
            </div>

            <div className="flex items-center gap-3">
              {serverTimeIST && (
                <span className="hidden font-numeric text-xs text-slate-500 dark:text-slate-400 md:inline">
                  {serverTimeIST}
                </span>
              )}
              <button
                type="button"
                onClick={onToggleTheme}
                aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
                className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-200 focus:outline-none focus:ring-2 focus:ring-emerald-500 dark:border-slate-700 dark:bg-[#1A1E2F] dark:text-slate-200 dark:hover:bg-slate-800"
              >
                {theme === "dark" ? (
                  <>
                    <Sun className="h-4 w-4 text-amber-400" />
                    <span className="hidden sm:inline">Light</span>
                  </>
                ) : (
                  <>
                    <Moon className="h-4 w-4 text-slate-700" />
                    <span className="hidden sm:inline">Dark</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Mobile Drawer Menu */}
          {mobileMenuOpen && (
            <nav
              className="border-t border-slate-200 bg-white px-4 py-3 dark:border-slate-800 dark:bg-[#0E1223] lg:hidden"
              aria-label="Mobile Navigation"
            >
              <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const active = activeRoute === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleNav(item.id)}
                      className={`flex cursor-pointer items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium ${
                        active
                          ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                          : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-[#1A1E2F]"
                      }`}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4" />
                        <span>{item.label}</span>
                      </span>
                      {item.phaseBadge && (
                        <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                          {item.phaseBadge}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </nav>
          )}
        </header>

        <main className="flex-1 p-4 sm:p-6 pb-20 lg:pb-8">{children}</main>
      </div>
    </div>
  );
};
