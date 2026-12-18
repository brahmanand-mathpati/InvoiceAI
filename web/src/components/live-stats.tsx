"use client";

import { formatDuration } from "@/lib/process";
import { useHydrated, useInvoices } from "@/lib/store";

/** Real counts from this browser's saved invoices. Nothing here is made up. */
export function LiveCount() {
  const hydrated = useHydrated();
  const n = useInvoices().length;
  return (
    <p className="flex items-center justify-center gap-2">
      <span className="label-mono">Invoices checked in this browser:</span>
      <span className="chip-mono min-w-6 text-center">{hydrated ? n : "–"}</span>
    </p>
  );
}

export function LiveStrip() {
  const hydrated = useHydrated();
  const all = useInvoices();
  const avg = all.length ? all.reduce((a, r) => a + r.processingMs, 0) / all.length : 0;
  const items: [string, string][] = [
    ["Invoices read", String(all.length)],
    ["Flagged for review", String(all.filter((r) => r.status === "Needs review").length)],
    ["Approved", String(all.filter((r) => r.status === "Approved").length)],
    ["Avg. time per invoice", all.length ? formatDuration(avg) : "–"],
    ["Read by Groq backup", String(all.filter((r) => r.provider === "Groq").length)],
  ];
  return (
    <ul className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 border-b py-4" aria-label="Your numbers so far">
      {items.map(([k, v]) => (
        <li key={k} className="flex items-center gap-2">
          <span className="label-mono">{k}:</span>
          <span className="chip-mono">{hydrated ? v : "–"}</span>
        </li>
      ))}
    </ul>
  );
}
