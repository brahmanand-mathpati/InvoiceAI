import type { InvoiceRecord } from "./schema";

/** Stop a cell like "=HYPERLINK(...)" from running as a formula when the CSV is opened in Excel. */
export function safeCell(v: unknown): string {
  if (v === null || v === undefined) return "";
  let s = String(v);
  if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

const COLUMNS: [string, (r: InvoiceRecord) => unknown][] = [
  ["file_name", (r) => r.fileName],
  ["status", (r) => r.status],
  ["vendor_name", (r) => r.data.vendor_name],
  ["vendor_address", (r) => r.data.vendor_address],
  ["invoice_number", (r) => r.data.invoice_number],
  ["invoice_date", (r) => r.data.invoice_date],
  ["due_date", (r) => r.data.due_date],
  ["currency", (r) => r.data.currency],
  ["payment_terms", (r) => r.data.payment_terms],
  ["subtotal", (r) => r.data.subtotal],
  ["tax", (r) => r.data.tax],
  ["total", (r) => r.data.total],
  ["line_items", (r) => r.data.line_items.length],
  ["warnings", (r) => r.warnings.join(" | ")],
  ["processed_with", (r) => r.provider],
];

export function toCsv(records: InvoiceRecord[]): string {
  const head = COLUMNS.map(([h]) => h).join(",");
  const rows = records.map((r) => COLUMNS.map(([, get]) => safeCell(get(r))).join(","));
  return [head, ...rows].join("\r\n");
}

export function toJson(records: InvoiceRecord[]): string {
  return JSON.stringify(
    records.map((r) => ({
      file_name: r.fileName,
      status: r.status,
      warnings: r.warnings,
      processed_with: r.provider,
      ...r.data,
    })),
    null,
    2,
  );
}

export function download(name: string, text: string, type: string) {
  // BOM so Excel reads accents and currency signs in the CSV correctly.
  const blob = new Blob([type === "text/csv" ? "﻿" + text : text], { type: `${type};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
