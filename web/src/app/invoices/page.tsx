"use client";

import { ArrowDown, ArrowUp, ChevronDown, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { StatusBadge } from "@/components/badges";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { money, normalise } from "@/lib/checks";
import { download, toCsv, toJson } from "@/lib/export";
import type { InvoiceRecord, Status } from "@/lib/schema";
import { useHydrated, useInvoices } from "@/lib/store";
import { cn } from "@/lib/utils";

const FILTERS: ("All" | Status)[] = ["All", "Needs review", "Processed", "Approved"];

type SortKey = "status" | "vendor" | "date" | "total";
const STATUS_ORDER: Record<Status, number> = { "Needs review": 0, Processed: 1, Approved: 2 };
const SORTERS: Record<SortKey, (r: InvoiceRecord) => string | number> = {
  status: (r) => STATUS_ORDER[r.status],
  vendor: (r) => (r.data.vendor_name ?? "").toLowerCase(),
  date: (r) => r.data.invoice_date ?? "",
  total: (r) => r.data.total ?? -Infinity,
};

function SortHeader({
  k,
  label,
  sort,
  onSort,
  right,
}: {
  k: SortKey;
  label: string;
  sort: { key: SortKey; dir: 1 | -1 };
  onSort: (k: SortKey) => void;
  right?: boolean;
}) {
  const active = sort.key === k;
  const Icon = sort.dir === 1 ? ArrowUp : ArrowDown;
  return (
    <th
      aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
      className={cn("px-3 py-2.5 font-medium", right && "text-right")}
    >
      <button
        onClick={() => onSort(k)}
        className={cn(
          "inline-flex items-center gap-1 rounded uppercase outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
          active && "text-foreground",
        )}
      >
        {label}
        <Icon className={cn("size-3", !active && "opacity-0")} aria-hidden />
      </button>
    </th>
  );
}

export default function InvoicesPage() {
  const router = useRouter();
  const hydrated = useHydrated();
  const all = useInvoices();
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("All");
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "status", dir: 1 });
  const onSort = (key: SortKey) =>
    setSort((s) => (s.key === key ? { key, dir: s.dir === 1 ? -1 : 1 } : { key, dir: key === "total" || key === "date" ? -1 : 1 }));

  const counts = useMemo(() => {
    const c: Record<string, number> = { All: all.length };
    for (const r of all) c[r.status] = (c[r.status] ?? 0) + 1;
    return c;
  }, [all]);

  const rows = useMemo(() => {
    const needle = normalise(q);
    return all.filter(
      (r) =>
        (filter === "All" || r.status === filter) &&
        (!needle ||
          [r.data.vendor_name, r.data.invoice_number, r.fileName].some((s) => normalise(s).includes(needle))),
    );
  }, [all, q, filter]);

  const sorted = useMemo(() => {
    const get = SORTERS[sort.key];
    return [...rows].sort((a, b) => {
      const x = get(a);
      const y = get(b);
      if (x < y) return -sort.dir;
      if (x > y) return sort.dir;
      return (b.data.invoice_date ?? "").localeCompare(a.data.invoice_date ?? "");
    });
  }, [rows, sort]);

  const totalsByCur = useMemo(() => {
    const m = new Map<string, number>();
    for (const r of rows) if (r.data.total !== null) m.set(r.data.currency ?? "", (m.get(r.data.currency ?? "") ?? 0) + r.data.total);
    return [...m.entries()].map(([c, v]) => money(v, c || null)).join(" + ");
  }, [rows]);

  const stamp = () => new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-6">
      <div className="rise flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-medium tracking-[-0.025em]">Invoices</h1>
          <p className="mt-1 text-muted-foreground">
            {counts["Needs review"]
              ? `${counts["Needs review"]} need${counts["Needs review"] === 1 ? "s" : ""} a second look.`
              : "Nothing is waiting for review."}
          </p>
        </div>
        <DropdownMenu>
          <DropdownMenuTrigger render={<Button variant="outline" disabled={!rows.length} />}>
            Export {rows.length} <ChevronDown aria-hidden />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onClick={() => download(`invoices-${stamp()}.csv`, toCsv(rows), "text/csv")}>CSV</DropdownMenuItem>
            <DropdownMenuItem onClick={() => download(`invoices-${stamp()}.json`, toJson(rows), "application/json")}>
              JSON
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search vendor, number or file"
            aria-label="Search invoices"
            className="bg-card pl-8"
          />
        </div>
        <div role="radiogroup" aria-label="Filter by status" className="flex flex-wrap gap-1 rounded-lg border bg-card p-1">
          {FILTERS.map((f) => (
            <button
              key={f}
              role="radio"
              aria-checked={filter === f}
              onClick={() => setFilter(f)}
              className={cn(
                "rounded-md px-2.5 py-1 text-sm whitespace-nowrap text-muted-foreground transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                filter === f ? "bg-foreground font-medium text-background" : "hover:text-foreground",
              )}
            >
              {f} <span className="font-mono text-[11px] tabular opacity-70">{counts[f] ?? 0}</span>
            </button>
          ))}
        </div>
      </div>

      {!hydrated ? (
        <Skeleton className="h-96" />
      ) : all.length === 0 ? (
        <div className="space-y-3 rounded-xl border border-dashed bg-card p-10 text-center">
          <p className="font-medium">No invoices yet</p>
          <p className="text-sm text-muted-foreground">Upload one, or process a bundled sample to see how it works.</p>
          <Button nativeButton={false} render={<Link href="/upload" />}>
            Upload invoices
          </Button>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <div className="overflow-x-auto">
          <table className="w-full min-w-[44rem] text-sm">
            <thead className="label-mono border-b bg-muted text-left">
              <tr>
                <SortHeader k="status" label="Status" sort={sort} onSort={onSort} />
                <SortHeader k="vendor" label="Vendor" sort={sort} onSort={onSort} />
                <th className="px-3 py-2.5 font-medium">Invoice no.</th>
                <SortHeader k="date" label="Date" sort={sort} onSort={onSort} />
                <SortHeader k="total" label="Total" sort={sort} onSort={onSort} right />
                <th className="px-3 py-2.5 font-medium">Issue</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {rows.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-3 py-8 text-center text-muted-foreground">
                    No invoices match &ldquo;{q || filter}&rdquo;.{" "}
                    <button className="font-medium underline underline-offset-4" onClick={() => (setQ(""), setFilter("All"))}>
                      Clear filters
                    </button>
                  </td>
                </tr>
              )}
              {sorted.map((r) => (
                <tr
                  key={r.id}
                  onClick={() => router.push(`/review/${r.id}`)}
                  className="cursor-pointer transition-colors hover:bg-muted/60"
                >
                  <td className="px-3 py-2.5">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="px-3 py-2.5">
                    <Link href={`/review/${r.id}`} className="font-medium hover:underline" onClick={(e) => e.stopPropagation()}>
                      {r.data.vendor_name ?? <span className="text-muted-foreground">Unknown vendor</span>}
                    </Link>
                    {r.seed && <span className="ml-2 text-xs text-muted-foreground">sample</span>}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-xs whitespace-nowrap">{r.data.invoice_number ?? "—"}</td>
                  <td className="px-3 py-2.5 whitespace-nowrap tabular">{r.data.invoice_date ?? "—"}</td>
                  <td className="px-3 py-2.5 text-right whitespace-nowrap tabular">
                    {r.data.total === null ? "—" : money(r.data.total, r.data.currency)}
                  </td>
                  <td className="max-w-72 truncate px-3 py-2.5 text-xs text-warning" title={r.warnings.join("\n")}>
                    {r.warnings[0] ?? ""}
                    {r.warnings.length > 1 && <span className="text-muted-foreground"> +{r.warnings.length - 1}</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          {rows.length > 0 && (
            <p className="flex flex-wrap justify-between gap-2 border-t bg-muted/40 px-3 py-2 text-xs text-muted-foreground tabular">
              <span>
                Showing {rows.length} of {all.length}
              </span>
              <span>Total {totalsByCur}</span>
            </p>
          )}
        </div>
      )}
    </div>
  );
}
