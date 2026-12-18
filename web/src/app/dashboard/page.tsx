"use client";

import Link from "next/link";
import { useMemo } from "react";
import { toast } from "sonner";
import { StatusBadge } from "@/components/badges";
import { BarListChart, MonthlyChart, type BarDatum } from "@/components/bar-list-chart";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { money } from "@/lib/checks";
import { formatDuration } from "@/lib/process";
import { deleteInvoices, useHydrated, useInvoices } from "@/lib/store";

function Kpi({ label, value, note, href }: { label: string; value: string; note?: string; href?: string }) {
  const body = (
    <>
      <p className="label-mono">{label}</p>
      <p className="mt-1 text-3xl font-medium tracking-[-0.025em] tabular">{value}</p>
      {note && <p className="mt-1 text-xs text-muted-foreground">{note}</p>}
    </>
  );
  return href ? (
    <Link href={href} className="rounded-xl border bg-card p-5 transition-colors hover:border-foreground/40">
      {body}
    </Link>
  ) : (
    <div className="rounded-xl border bg-card p-5">{body}</div>
  );
}

const sortDesc = (m: Map<string, number>, top?: number): BarDatum[] =>
  [...m.entries()]
    .map(([name, value]) => ({ name, value: Math.round(value * 100) / 100 }))
    .filter((d) => d.value > 0)
    .sort((a, b) => b.value - a.value)
    .slice(0, top);

export default function DashboardPage() {
  const hydrated = useHydrated();
  const all = useInvoices();

  const s = useMemo(() => {
    // Totals in different currencies cannot be added, so the dashboard uses the most common one.
    const byCur = new Map<string, number>();
    for (const r of all) if (r.data.currency) byCur.set(r.data.currency, (byCur.get(r.data.currency) ?? 0) + 1);
    const currency = [...byCur.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "USD";
    const inCur = all.filter((r) => r.data.currency === currency);
    const otherCur = all.length - inCur.length;

    const spend = inCur.reduce((a, r) => a + (r.data.total ?? 0), 0);
    const avgMs = all.length ? all.reduce((a, r) => a + r.processingMs, 0) / all.length : 0;

    const months = new Map<string, number>();
    for (const r of inCur) {
      const m = r.data.invoice_date?.slice(0, 7);
      if (m && /^\d{4}-\d{2}$/.test(m)) months.set(m, (months.get(m) ?? 0) + (r.data.total ?? 0));
    }
    const monthly = [...months.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .slice(-6)
      .map(([m, v]) => ({
        name: new Date(`${m}-01T00:00:00`).toLocaleDateString("en-US", { month: "short", year: "2-digit" }),
        value: Math.round(v * 100) / 100,
      }));
    const cats = new Map<string, number>();
    const vendors = new Map<string, number>();
    for (const r of inCur) {
      for (const li of r.data.line_items) cats.set(li.category ?? "Other", (cats.get(li.category ?? "Other") ?? 0) + (li.amount ?? 0));
      const v = r.data.vendor_name ?? "Unknown vendor";
      vendors.set(v, (vendors.get(v) ?? 0) + (r.data.total ?? 0));
    }
    return {
      currency,
      otherCur,
      spend,
      avgMs,
      review: all.filter((r) => r.status === "Needs review").length,
      queue: all.filter((r) => r.status === "Needs review").slice(0, 5),
      monthly,
      approved: all.filter((r) => r.status === "Approved").length,
      seeds: all.filter((r) => r.seed).map((r) => r.id),
      cats: sortDesc(cats),
      vendors: sortDesc(vendors, 6),
    };
  }, [all]);

  if (!hydrated) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <Skeleton className="h-72" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="rise flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-medium tracking-[-0.025em]">Dashboard</h1>
          <p className="mt-1 text-muted-foreground">
            {all.length} invoices, {s.approved} approved.
            {s.otherCur > 0 && ` ${s.otherCur} in other currencies are left out of the spend figures.`}
          </p>
        </div>
        {s.seeds.length > 0 && (
          <div className="flex items-center gap-3 rounded-lg border border-dashed bg-card px-3 py-2 text-sm">
            <span className="text-muted-foreground">Includes {s.seeds.length} made-up sample invoices.</span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                deleteInvoices(s.seeds);
                toast.success("Sample invoices removed.");
              }}
            >
              Remove them
            </Button>
          </div>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi label="Total spend" value={money(s.spend, s.currency)} note="Invoice totals, tax included" />
        <Kpi label="Invoices" value={String(all.length)} />
        <Kpi label="Avg. processing time" value={all.length ? formatDuration(s.avgMs) : "—"} note="Upload to checked data" />
        <Kpi
          label="Needs review"
          value={String(s.review)}
          note={s.review ? "Open the list" : "All clear"}
          href={s.review ? "/invoices" : undefined}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <MonthlyChart data={s.monthly} currency={s.currency} />
        <section aria-labelledby="queue" className="flex flex-col rounded-xl border bg-card p-5">
          <h2 id="queue" className="font-medium">
            Waiting for you
          </h2>
          <p className="text-xs text-muted-foreground">Invoices a check flagged</p>
          {s.queue.length === 0 ? (
            <p className="flex flex-1 items-center justify-center py-8 text-sm text-muted-foreground">
              Nothing to review. Every invoice passed its checks.
            </p>
          ) : (
            <ul className="mt-3 flex-1 divide-y">
              {s.queue.map((r) => (
                <li key={r.id}>
                  <Link href={`/review/${r.id}`} className="group block py-2.5">
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium group-hover:underline">{r.data.vendor_name ?? r.fileName}</span>
                      <StatusBadge status={r.status} />
                    </span>
                    <span className="mt-0.5 block truncate text-xs text-warning">{r.warnings[0]}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          {s.review > s.queue.length && (
            <Link href="/invoices" className="mt-2 text-xs font-medium underline underline-offset-4">
              See all {s.review}
            </Link>
          )}
        </section>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <BarListChart
          title="Where does the money go?"
          caption={`Line-item amounts by category, before tax, ${s.currency}`}
          data={s.cats}
          currency={s.currency}
        />
        <BarListChart
          title="Which vendors cost the most?"
          caption={`Top ${s.vendors.length} vendors by invoice total, ${s.currency}`}
          data={s.vendors}
          currency={s.currency}
        />
      </div>
    </div>
  );
}
