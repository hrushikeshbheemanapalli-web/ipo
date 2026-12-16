import React from "react";

interface StatusBadgeProps {
  variant: "green" | "red" | "amber" | "blue" | "neutral" | "demo";
  children: React.ReactNode;
}

const VARIANT_CLASSES: Record<StatusBadgeProps["variant"], string> = {
  green:
    "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/30",
  red: "bg-rose-500/15 text-rose-700 dark:text-rose-400 border-rose-500/30",
  amber:
    "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30",
  blue: "bg-sky-500/15 text-sky-700 dark:text-sky-400 border-sky-500/30",
  neutral:
    "bg-slate-500/15 text-slate-700 dark:text-slate-300 border-slate-500/30",
  demo: "bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/40 font-semibold",
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ variant, children }) => {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium tracking-wide ${VARIANT_CLASSES[variant]}`}
    >
      {children}
    </span>
  );
};

export function getIPOStatusBadge(status: string): {
  variant: StatusBadgeProps["variant"];
  label: string;
} {
  switch (status) {
    case "OPEN":
      return { variant: "green", label: "Open" };
    case "UPCOMING":
      return { variant: "blue", label: "Upcoming" };
    case "CLOSED_AWAITING_ALLOTMENT":
      return { variant: "amber", label: "Awaiting Allotment" };
    case "LISTED":
      return { variant: "neutral", label: "Listed" };
    case "WITHDRAWN":
      return { variant: "red", label: "Withdrawn" };
    default:
      return { variant: "neutral", label: status };
  }
}
