import type { Extraction, InvoiceRecord, Status } from "./schema";

/** Allowed rounding difference, in the invoice's currency. */
export const TOLERANCE = 0.02;

const REQUIRED: [keyof Extraction, string][] = [
  ["vendor_name", "vendor"],
  ["invoice_number", "invoice number"],
  ["invoice_date", "invoice date"],
  ["total", "total"],
];

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export function money(n: number, currency?: string | null): string {
  const s = n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency ? `${currency} ${s}` : s;
}

export function normalise(s: string | null | undefined): string {
  return (s ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");
}

export type DuplicateKey = Pick<InvoiceRecord, "id"> & {
  vendor_name: string | null;
  invoice_number: string | null;
};

/**
 * Plain-code checks on an extraction. Returns one sentence per problem.
 * `others` are the invoices already saved (used for the duplicate check).
 */
export function runChecks(d: Extraction, others: DuplicateKey[] = [], selfId?: string): string[] {
  const out: string[] = [];
  const cur = d.currency;

  const missing = REQUIRED.filter(([k]) => d[k] === null || d[k] === "").map(([, label]) => label);
  if (missing.length) out.push(`Missing ${missing.join(", ")}.`);

  for (const [k, label] of [["invoice_date", "Invoice date"], ["due_date", "Due date"]] as const) {
    const v = d[k];
    if (v && (!ISO_DATE.test(v) || Number.isNaN(Date.parse(v)))) {
      out.push(`${label} "${v}" is not a real date in YYYY-MM-DD form.`);
    }
  }

  const amounts = d.line_items.map((li) => li.amount).filter((a): a is number => a !== null);
  if (d.subtotal !== null && amounts.length) {
    const sum = amounts.reduce((a, b) => a + b, 0);
    if (Math.abs(sum - d.subtotal) > TOLERANCE) {
      out.push(
        `Line items add up to ${money(sum, cur)}, but the subtotal says ${money(d.subtotal, cur)}.`,
      );
    }
  }

  if (d.subtotal !== null && d.total !== null) {
    const expected = d.subtotal + (d.tax ?? 0);
    const diff = d.total - expected;
    if (Math.abs(diff) > TOLERANCE) {
      out.push(
        `Subtotal + tax = ${money(expected, cur)}, but the total says ${money(d.total, cur)} ` +
          `(${money(Math.abs(diff), cur)} ${diff > 0 ? "more" : "less"}).`,
      );
    }
  }

  const v = normalise(d.vendor_name);
  const n = normalise(d.invoice_number);
  if (v && n) {
    const dup = others.find(
      (o) => o.id !== selfId && normalise(o.vendor_name) === v && normalise(o.invoice_number) === n,
    );
    if (dup) out.push(`Possible duplicate: ${d.vendor_name} ${d.invoice_number} is already saved.`);
  }

  return out;
}

/** Which form fields a warning from runChecks is about, so the review form can mark them. */
export function warningFields(warnings: string[]): Set<string> {
  const out = new Set<string>();
  for (const w of warnings) {
    if (w.startsWith("Missing ")) {
      for (const [k, label] of REQUIRED) if (w.includes(label)) out.add(k);
    } else if (w.startsWith("Invoice date")) out.add("invoice_date");
    else if (w.startsWith("Due date")) out.add("due_date");
    else if (w.startsWith("Line items add up")) ["subtotal", "line_items"].forEach((k) => out.add(k));
    else if (w.startsWith("Subtotal + tax")) out.add("total");
    else if (w.startsWith("Possible duplicate")) ["vendor_name", "invoice_number"].forEach((k) => out.add(k));
  }
  return out;
}

export function statusFor(warnings: string[]): Status {
  return warnings.length ? "Needs review" : "Processed";
}
