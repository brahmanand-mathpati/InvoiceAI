import { z } from "zod";

export const CATEGORIES = [
  "Software",
  "Cloud",
  "Travel",
  "Office",
  "Marketing",
  "Services",
  "Utilities",
  "Other",
] as const;
export type Category = (typeof CATEGORIES)[number];

/** Fields that get a confidence score from the model. */
export const CONFIDENCE_FIELDS = [
  "vendor_name",
  "vendor_address",
  "invoice_number",
  "invoice_date",
  "due_date",
  "currency",
  "payment_terms",
  "line_items",
  "subtotal",
  "tax",
  "total",
] as const;
export type ConfidenceField = (typeof CONFIDENCE_FIELDS)[number];

// Models sometimes send "1,234.50" or "$99" instead of a number. Accept those, never guess.
const money = z.preprocess((v) => {
  if (v === undefined || v === null || v === "") return null;
  if (typeof v === "string") {
    const cleaned = v.replace(/[^0-9.\-]/g, "");
    if (cleaned === "" || cleaned === "-" || cleaned === ".") return null;
    const n = Number(cleaned);
    return Number.isFinite(n) ? n : v;
  }
  return v;
}, z.number().nullable());

const text = z.preprocess(
  (v) => (v === undefined || (typeof v === "string" && v.trim() === "") ? null : v),
  z.string().nullable(),
);

const category = z.preprocess((v) => {
  if (v === undefined || v === null || v === "") return null;
  const hit = CATEGORIES.find((c) => c.toLowerCase() === String(v).toLowerCase());
  return hit ?? "Other";
}, z.enum(CATEGORIES).nullable());

export const LineItemSchema = z.object({
  description: text,
  quantity: money,
  unit_price: money,
  amount: money,
  category,
});
export type LineItem = z.infer<typeof LineItemSchema>;

export const ExtractionSchema = z.object({
  vendor_name: text,
  vendor_address: text,
  invoice_number: text,
  invoice_date: text,
  due_date: text,
  currency: text,
  payment_terms: text,
  line_items: z.preprocess((v) => v ?? [], z.array(LineItemSchema)),
  subtotal: money,
  tax: money,
  total: money,
  // A bad confidence block should never throw away a good extraction.
  field_confidence: z
    .record(z.string(), z.number().min(0).max(1).nullable())
    .catch({}),
});
export type Extraction = z.infer<typeof ExtractionSchema>;

export type Status = "Processed" | "Needs review" | "Approved";
export type Provider = "Gemini" | "Groq" | "Precomputed sample";

export interface InvoiceRecord {
  id: string;
  fileName: string;
  fileType: string;
  /** data: URL (small uploads) or /samples/... path. Missing for big files. */
  preview?: string;
  data: Extraction;
  status: Status;
  warnings: string[];
  provider: Provider;
  model?: string;
  processingMs: number;
  createdAt: string;
  approvedAt?: string;
  /** Part of the 15 seeded demo invoices. */
  seed?: boolean;
  sampleId?: string;
}

export const EMPTY_EXTRACTION: Extraction = {
  vendor_name: null,
  vendor_address: null,
  invoice_number: null,
  invoice_date: null,
  due_date: null,
  currency: null,
  payment_terms: null,
  line_items: [],
  subtotal: null,
  tax: null,
  total: null,
  field_confidence: {},
};
