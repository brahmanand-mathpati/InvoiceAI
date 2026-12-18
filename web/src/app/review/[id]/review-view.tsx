"use client";

import { AlertTriangle, Check, ChevronDown, ChevronLeft, ChevronRight, ExternalLink, Loader2, Plus, Trash2, X } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ConfidenceBadge, ProviderLabel, StatusBadge, confidenceLevel } from "@/components/badges";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { TOLERANCE, money, warningFields } from "@/lib/checks";
import { download, toCsv, toJson } from "@/lib/export";
import { STEP_LABEL, callExtract, formatDuration, originalFile, type Step } from "@/lib/process";
import { CATEGORIES, type Extraction, type InvoiceRecord, type LineItem } from "@/lib/schema";
import { deleteInvoices, getInvoices, recheck, updateInvoice, useHydrated, useInvoices } from "@/lib/store";
import { cn } from "@/lib/utils";

type TextKey = "vendor_name" | "vendor_address" | "invoice_number" | "invoice_date" | "due_date" | "currency" | "payment_terms";
type NumKey = "subtotal" | "tax" | "total";

const TEXT_FIELDS: { key: TextKey; label: string; placeholder?: string; wide?: boolean }[] = [
  { key: "vendor_name", label: "Vendor" },
  { key: "invoice_number", label: "Invoice no." },
  { key: "vendor_address", label: "Vendor address", wide: true },
  { key: "invoice_date", label: "Invoice date", placeholder: "YYYY-MM-DD" },
  { key: "due_date", label: "Due date", placeholder: "YYYY-MM-DD" },
  { key: "currency", label: "Currency", placeholder: "USD" },
  { key: "payment_terms", label: "Payment terms" },
];

const toNum = (s: string): number | null => {
  if (s.trim() === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
};

function Preview({ rec }: { rec: InvoiceRecord }) {
  // Chrome will not show a data: PDF in a frame, so data URLs become blob URLs first.
  const [blob, setBlob] = useState<{ src: string; url: string } | null>(null);
  const isData = rec.preview?.startsWith("data:") ?? false;
  useEffect(() => {
    if (!rec.preview || !isData) return;
    const src = rec.preview;
    let made: string | null = null;
    fetch(src)
      .then((r) => r.blob())
      .then((b) => setBlob({ src, url: (made = URL.createObjectURL(b)) }));
    return () => {
      if (made) URL.revokeObjectURL(made);
    };
  }, [rec.preview, isData]);
  const url = !rec.preview ? null : isData ? (blob?.src === rec.preview ? blob.url : null) : rec.preview;

  if (!rec.preview) {
    return (
      <div className="flex h-full min-h-80 flex-col items-center justify-center gap-2 rounded-xl border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">
        <p className="font-medium text-foreground">No preview kept for this file</p>
        <p>
          {rec.seed
            ? "This is one of the 15 sample invoices; it has no file behind it."
            : "Files over 1.5 MB are not stored in the browser, so only the extracted data is here."}
        </p>
      </div>
    );
  }
  if (!url) return <Skeleton className="h-[70vh] w-full" />;
  return (
    <div className="overflow-hidden rounded-xl border bg-card">
      <div className="flex items-center justify-between gap-3 border-b px-3 py-2 text-xs">
        <span className="truncate font-medium">{rec.fileName}</span>
        <a href={url} target="_blank" rel="noreferrer" className="flex shrink-0 items-center gap-1 text-muted-foreground hover:text-foreground">
          Open original <ExternalLink className="size-3" aria-hidden />
        </a>
      </div>
      {rec.fileType === "application/pdf" ? (
        <iframe src={`${url}#toolbar=0&view=FitH`} title={`Preview of ${rec.fileName}`} className="h-[72vh] w-full bg-white" />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element -- blob/data URLs, not optimisable
        <img src={url} alt={`Invoice ${rec.fileName}`} className="w-full bg-white" />
      )}
    </div>
  );
}

function SumCheck({ subtotal, tax, total, currency }: { subtotal: number; tax: number; total: number; currency: string | null }) {
  const expected = subtotal + tax;
  const ok = Math.abs(total - expected) <= TOLERANCE;
  return (
    <p
      className={cn(
        "mt-1 flex items-center justify-end gap-1.5 rounded-md px-2 py-1 text-xs tabular",
        ok ? "text-success" : "bg-warning-bg text-warning",
      )}
    >
      {ok ? <Check className="size-3.5" aria-hidden /> : <AlertTriangle className="size-3.5" aria-hidden />}
      {money(subtotal)} + {money(tax)} = {money(expected, currency)}
      {ok ? " matches the total" : ` ≠ ${money(total)}`}
    </p>
  );
}

export function ReviewView({ id }: { id: string }) {
  const router = useRouter();
  const hydrated = useHydrated();
  const invoices = useInvoices();
  const rec = invoices.find((r) => r.id === id);
  const [reStep, setReStep] = useState<Step | null>(null);

  if (!hydrated) {
    return (
      <div className="grid gap-6 lg:grid-cols-2">
        <Skeleton className="h-[70vh]" />
        <Skeleton className="h-[70vh]" />
      </div>
    );
  }
  if (!rec) {
    return (
      <div className="mx-auto max-w-md space-y-3 py-20 text-center">
        <h1 className="text-xl font-semibold">Invoice not found</h1>
        <p className="text-muted-foreground">It may have been deleted, or it was saved in another browser.</p>
        <Button nativeButton={false} render={<Link href="/invoices" />}>
          Back to invoices
        </Button>
      </div>
    );
  }

  const d = rec.data;
  const conf = d.field_confidence;
  const flagged = warningFields(rec.warnings);
  const flagCls = (k: string) => (flagged.has(k) ? "border-warning ring-3 ring-warning/15" : "");
  const queue = invoices.filter((r) => r.status === "Needs review");
  const qi = queue.findIndex((r) => r.id === rec.id);

  function save(next: Extraction) {
    const r = { ...rec!, data: next, status: rec!.status === "Approved" ? ("Processed" as const) : rec!.status };
    const { warnings, status } = recheck(r);
    const res = updateInvoice(rec!.id, { data: next, warnings, status, approvedAt: undefined });
    if (!res.ok) toast.error(res.message);
  }
  const setText = (k: TextKey, v: string) => save({ ...d, [k]: v.trim() === "" ? null : v });
  const setNum = (k: NumKey, v: string) => save({ ...d, [k]: toNum(v) });
  const setLine = (i: number, p: Partial<LineItem>) =>
    save({ ...d, line_items: d.line_items.map((li, j) => (j === i ? { ...li, ...p } : li)) });

  function approve() {
    updateInvoice(rec!.id, { status: "Approved", approvedAt: new Date().toISOString() });
    toast.success(
      rec!.warnings.length
        ? `Approved with ${rec!.warnings.length} open warning${rec!.warnings.length > 1 ? "s" : ""}.`
        : "Approved.",
    );
    const next = getInvoices().find((r) => r.id !== rec!.id && r.status === "Needs review");
    if (next) router.push(`/review/${next.id}`);
  }

  async function reextract() {
    const file = await originalFile(rec!);
    if (!file) return;
    setReStep("uploading");
    try {
      const res = await callExtract(file, { sampleId: rec!.sampleId, selfId: rec!.id, onStep: setReStep });
      updateInvoice(rec!.id, {
        data: res.data,
        warnings: res.warnings,
        status: res.status,
        provider: res.provider,
        model: res.model,
        processingMs: res.processingMs,
        approvedAt: undefined,
      });
      toast.success(`Extracted again with ${res.provider} in ${formatDuration(res.processingMs)}.`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setReStep(null);
    }
  }

  const lineSum = d.line_items.reduce((a, li) => a + (li.amount ?? 0), 0);

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <div className="lg:sticky lg:top-20 lg:self-start">
        <Preview rec={rec} />
      </div>

      <div className="rise min-w-0 space-y-6 rounded-xl border bg-card p-5 sm:p-6">
        {queue.length > 0 && (
          <nav aria-label="Review queue" className="-mx-5 -mt-5 flex items-center justify-between gap-2 rounded-t-xl border-b bg-muted/60 px-5 py-2 text-sm sm:-mx-6 sm:-mt-6 sm:px-6">
            <span className="text-muted-foreground">
              {qi >= 0 ? (
                <>
                  Needs review <span className="font-medium text-foreground tabular">{qi + 1}</span> of{" "}
                  <span className="tabular">{queue.length}</span>
                </>
              ) : (
                <>
                  <span className="font-medium text-foreground tabular">{queue.length}</span> other invoice{queue.length > 1 ? "s" : ""} need review
                </>
              )}
            </span>
            <span className="flex gap-1">
              <Button
                size="icon-sm"
                variant="ghost"
                aria-label="Previous invoice to review"
                disabled={qi <= 0}
                onClick={() => router.push(`/review/${queue[qi - 1].id}`)}
              >
                <ChevronLeft aria-hidden />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={qi === queue.length - 1}
                onClick={() => router.push(`/review/${queue[qi + 1]?.id ?? queue[0].id}`)}
              >
                Next <ChevronRight aria-hidden />
              </Button>
            </span>
          </nav>
        )}
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="truncate text-2xl font-medium tracking-[-0.02em]">{d.vendor_name ?? rec.fileName}</h1>
            <StatusBadge status={rec.status} />
          </div>
          <p className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
            <span>{rec.fileName}</span>
            <ProviderLabel provider={rec.provider} model={rec.model} />
            <span>{formatDuration(rec.processingMs)}</span>
            {rec.seed && <span>Sample data</span>}
          </p>
        </div>

        {rec.warnings.length > 0 && (
          <div role="status" className="rounded-lg border border-warning/40 bg-warning-bg p-3 text-sm text-warning">
            <p className="flex items-center gap-1.5 font-medium">
              <AlertTriangle className="size-4" aria-hidden />
              Needs a second look
            </p>
            <ul className="mt-1 list-disc space-y-0.5 pl-6">
              {rec.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        <section aria-label="Invoice details" className="grid gap-4 sm:grid-cols-2">
          {TEXT_FIELDS.map((f) => {
            const low = confidenceLevel(conf[f.key])?.label === "Low";
            return (
              <div key={f.key} className={cn("space-y-1.5", f.wide && "sm:col-span-2")}>
                <div className="flex items-center justify-between gap-2">
                  <Label htmlFor={f.key}>{f.label}</Label>
                  <ConfidenceBadge value={d[f.key] === null ? null : conf[f.key]} />
                </div>
                <Input
                  id={f.key}
                  value={d[f.key] ?? ""}
                  placeholder={f.placeholder ?? "Not found"}
                  aria-invalid={low || undefined}
                  className={flagCls(f.key)}
                  onChange={(e) => setText(f.key, e.target.value)}
                />
              </div>
            );
          })}
        </section>

        <section aria-labelledby="lines" className="space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <h2 id="lines" className="text-sm font-medium">
                Line items
              </h2>
              <ConfidenceBadge value={d.line_items.length ? conf.line_items : null} />
            </div>
            <Button
              size="sm"
              variant="ghost"
              onClick={() =>
                save({
                  ...d,
                  line_items: [...d.line_items, { description: null, quantity: 1, unit_price: null, amount: null, category: "Other" }],
                })
              }
            >
              <Plus aria-hidden /> Add line
            </Button>
          </div>
          <div className={cn("overflow-x-auto rounded-lg border", flagged.has("line_items") && "border-warning")}>
            <table className="w-full min-w-[27rem] text-sm">
              <thead className="label-mono bg-muted text-left">
                <tr>
                  <th className="px-2 py-2 font-medium">Description</th>
                  <th className="w-16 px-2 py-2 text-right font-medium">Qty</th>
                  <th className="w-20 px-2 py-2 text-right font-medium">Price</th>
                  <th className="w-24 px-2 py-2 text-right font-medium">Amount</th>
                  <th className="w-24 px-2 py-2 font-medium">Category</th>
                  <th className="w-8" />
                </tr>
              </thead>
              <tbody className="divide-y">
                {d.line_items.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-3 py-4 text-center text-muted-foreground">
                      No line items were found. Add them if the invoice lists any.
                    </td>
                  </tr>
                )}
                {d.line_items.map((li, i) => (
                  <tr key={i}>
                    <td className="p-1">
                      <Input aria-label={`Line ${i + 1} description`} value={li.description ?? ""} onChange={(e) => setLine(i, { description: e.target.value || null })} className="border-transparent shadow-none" />
                    </td>
                    <td className="p-1">
                      <Input aria-label={`Line ${i + 1} quantity`} type="number" value={li.quantity ?? ""} onChange={(e) => setLine(i, { quantity: toNum(e.target.value) })} className="border-transparent px-1.5 text-right shadow-none tabular" />
                    </td>
                    <td className="p-1">
                      <Input aria-label={`Line ${i + 1} unit price`} type="number" step="0.01" value={li.unit_price ?? ""} onChange={(e) => setLine(i, { unit_price: toNum(e.target.value) })} className="border-transparent text-right shadow-none tabular" />
                    </td>
                    <td className="p-1">
                      <Input aria-label={`Line ${i + 1} amount`} type="number" step="0.01" value={li.amount ?? ""} onChange={(e) => setLine(i, { amount: toNum(e.target.value) })} className="border-transparent text-right shadow-none tabular" />
                    </td>
                    <td className="p-1">
                      <select
                        aria-label={`Line ${i + 1} category`}
                        value={li.category ?? ""}
                        onChange={(e) => setLine(i, { category: (e.target.value || null) as LineItem["category"] })}
                        className="h-8 w-full rounded-md border border-transparent bg-transparent px-1.5 text-sm outline-none hover:border-input focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-card"
                      >
                        <option value="">None</option>
                        {CATEGORIES.map((c) => (
                          <option key={c}>{c}</option>
                        ))}
                      </select>
                    </td>
                    <td className="p-1">
                      <Button size="icon-sm" variant="ghost" aria-label={`Remove line ${i + 1}`} onClick={() => save({ ...d, line_items: d.line_items.filter((_, j) => j !== i) })}>
                        <X aria-hidden />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {d.line_items.length > 0 && (
            <p className="text-right text-xs text-muted-foreground tabular">
              Lines add up to {money(lineSum, d.currency)}
            </p>
          )}
        </section>

        <section aria-label="Totals" className="ml-auto grid max-w-sm gap-2">
          {(["subtotal", "tax", "total"] as const).map((k) => (
            <div key={k} className="grid grid-cols-[1fr_9rem] items-center gap-3">
              <div className="flex items-center justify-end gap-2">
                <Label htmlFor={k} className={cn("capitalize", k === "total" && "font-semibold")}>
                  {k}
                </Label>
                <ConfidenceBadge value={d[k] === null ? null : conf[k]} />
              </div>
              <Input
                id={k}
                type="number"
                step="0.01"
                value={d[k] ?? ""}
                placeholder="Not found"
                onChange={(e) => setNum(k, e.target.value)}
                className={cn("text-right tabular", k === "total" && "font-semibold", flagCls(k))}
              />
            </div>
          ))}
          {d.subtotal !== null && d.total !== null && (
            <SumCheck subtotal={d.subtotal} tax={d.tax ?? 0} total={d.total} currency={d.currency} />
          )}
        </section>

        <div className="-mx-5 -mb-5 flex flex-wrap items-center gap-2 rounded-b-xl border-t bg-muted/40 px-5 py-4 sm:-mx-6 sm:-mb-6 sm:px-6">
          <Button onClick={approve} disabled={rec.status === "Approved"}>
            {rec.status === "Approved" ? "Approved" : "Approve"}
          </Button>
          <Tooltip>
            <TooltipTrigger render={<span />}>
              <Button variant="outline" onClick={reextract} disabled={!rec.preview || rec.seed || reStep !== null}>
                {reStep ? (
                  <>
                    <Loader2 className="animate-spin" aria-hidden /> {STEP_LABEL[reStep]}…
                  </>
                ) : (
                  "Re-extract"
                )}
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              {rec.preview && !rec.seed
                ? "Send the original file to the AI again. Your edits will be replaced."
                : "The original file is not stored, so it cannot be read again."}
            </TooltipContent>
          </Tooltip>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button variant="outline" />}>
              Export <ChevronDown aria-hidden />
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onClick={() => download(`${rec.fileName}.csv`, toCsv([rec]), "text/csv")}>CSV</DropdownMenuItem>
              <DropdownMenuItem onClick={() => download(`${rec.fileName}.json`, toJson([rec]), "application/json")}>JSON</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <Button
            variant="secondary"
            disabled={rec.status !== "Approved"}
            onClick={() => toast.info("Demo only: nothing was sent. A real build would post this bill to QuickBooks here.")}
            title={rec.status !== "Approved" ? "Approve the invoice first" : undefined}
          >
            Send to QuickBooks <span className="text-xs text-muted-foreground">(demo)</span>
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Delete this invoice"
            title="Delete this invoice"
            className="ml-auto text-destructive hover:text-destructive"
            onClick={() => {
              if (!confirm(`Delete ${rec.fileName}? This cannot be undone.`)) return;
              deleteInvoices([rec.id]);
              toast.success("Deleted.");
              router.push("/invoices");
            }}
          >
            <Trash2 aria-hidden />
          </Button>
        </div>
      </div>
    </div>
  );
}
