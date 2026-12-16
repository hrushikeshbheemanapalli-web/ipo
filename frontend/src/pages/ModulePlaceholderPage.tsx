import React from "react";
import { Hammer } from "lucide-react";

interface ModulePlaceholderPageProps {
  title: string;
  phase: string;
  description: string;
  plannedFeatures: string[];
}

export const ModulePlaceholderPage: React.FC<ModulePlaceholderPageProps> = ({
  title,
  phase,
  description,
  plannedFeatures,
}) => {
  return (
    <div className="mx-auto max-w-3xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-[#0E1223]">
      <div className="flex items-start gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-500">
          <Hammer className="h-5 w-5" aria-hidden="true" />
        </div>
        <div>
          <span className="inline-block rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-700 dark:text-amber-300">
            Scheduled for {phase}
          </span>
          <h2 className="mt-2 text-xl font-bold tracking-tight">{title}</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{description}</p>
          <ul className="mt-4 list-disc space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-400">
            {plannedFeatures.map((feat) => (
              <li key={feat}>{feat}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
