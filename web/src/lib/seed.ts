import { runChecks, statusFor } from "./checks";
import type { Category, InvoiceRecord, Status } from "./schema";

// 15 made-up invoices so the table and dashboard have something to show on first visit.
// They are marked seed: true and labelled "Sample data" in the UI, and can be removed.
type Row = [
  vendor: string,
  number: string,
  date: string,
  items: [string, number, number, Category][],
  taxRate: number,
  ms: number,
  approved: boolean,
  totalOverride?: number,
];

const ROWS: Row[] = [
  ["Nimbus Cloud Services", "NCS-2026-097", "2026-09-03", [["Compute instances (Sep)", 1, 1180, "Cloud"], ["Object storage, 2 TB", 2, 45, "Cloud"]], 0.08, 6200, true],
  ["Brightline Marketing", "BLM-2041", "2026-10-28", [["Campaign management, October", 1, 2400, "Marketing"], ["Ad creative set", 1, 650, "Marketing"]], 0, 7100, true],
  ["Tallyhook Software", "TH-88213", "2026-09-15", [["Team plan, 12 seats", 12, 29, "Software"]], 0.18, 5400, true],
  ["Copperleaf Office Supplies", "COS-7702", "2026-09-22", [["A4 paper, box", 20, 6.5, "Office"], ["Whiteboard markers", 6, 8, "Office"]], 0.1, 8300, true],
  ["Fernway Travel Co.", "TRV-54980", "2026-10-02", [["Flight BLR to DEL", 2, 145, "Travel"], ["Hotel, 2 nights", 2, 120, "Travel"]], 0.05, 9100, true],
  ["Gridline Power & Water", "GPW-2026-10", "2026-10-05", [["Electricity, September", 1, 412.6, "Utilities"], ["Water, September", 1, 38.4, "Utilities"]], 0, 6900, true],
  ["Quillstone Legal LLP", "QL-1189", "2026-10-09", [["Contract review", 6, 180, "Services"]], 0.18, 7800, true],
  ["Nimbus Cloud Services", "NCS-2026-108", "2026-10-03", [["Compute instances (Oct)", 1, 1215, "Cloud"], ["Object storage, 2 TB", 2, 45, "Cloud"]], 0.08, 5900, true],
  ["Tallyhook Software", "TH-89407", "2026-10-15", [["Team plan, 14 seats", 14, 29, "Software"]], 0.18, 5200, false],
  ["Harbourline Internet", "HLI-55102", "2026-10-18", [["Fibre 1 Gbps, October", 1, 89, "Utilities"]], 0.18, 6100, false],
  ["Brightline Marketing", "BLM-2077", "2026-11-25", [["Campaign management, November", 1, 2400, "Marketing"], ["Landing page copy", 1, 300, "Marketing"]], 0, 7400, false],
  ["Sparrow Design Studio", "SDS-310", "2026-11-04", [["Brand illustrations", 4, 220, "Marketing"], ["Revisions", 3, 60, "Services"]], 0, 8800, false, 1170],
  ["Copperleaf Office Supplies", "COS-7745", "2026-11-06", [["Ergonomic chair", 1, 289, "Office"], ["Monitor arm", 2, 74, "Office"]], 0.1, 7700, true],
  ["Fernway Travel Co.", "TRV-55102", "2026-11-08", [["Train tickets", 4, 22.5, "Travel"], ["Hotel, 1 night", 1, 135, "Travel"]], 0.05, 9600, false, 240],
  ["Pinemark Accounting", "PMA-0921", "2026-11-14", [["Monthly bookkeeping", 1, 750, "Services"], ["GST filing", 1, 120, "Services"]], 0.18, 6600, true],
];

const r2 = (n: number) => Math.round(n * 100) / 100;

export function seedInvoices(now = new Date()): InvoiceRecord[] {
  const out: InvoiceRecord[] = [];
  ROWS.forEach(([vendor, number, date, items, taxRate, ms, approved, totalOverride], i) => {
    const line_items = items.map(([description, quantity, unit_price, category]) => ({
      description, quantity, unit_price, amount: r2(quantity * unit_price), category,
    }));
    const subtotal = r2(line_items.reduce((a, li) => a + li.amount, 0));
    const tax = r2(subtotal * taxRate);
    const due = new Date(Date.parse(date) + 30 * 86_400_000).toISOString().slice(0, 10);
    const data = {
      vendor_name: vendor, vendor_address: null, invoice_number: number, invoice_date: date,
      due_date: due, currency: "USD", payment_terms: "Net 30", line_items,
      subtotal, tax, total: totalOverride ?? r2(subtotal + tax),
      field_confidence: {
        vendor_name: 0.97, vendor_address: null, invoice_number: 0.95, invoice_date: 0.94, due_date: 0.9,
        currency: 0.93, payment_terms: 0.88, line_items: 0.9, subtotal: 0.95, tax: 0.92, total: 0.96,
      },
    };
    const warnings = runChecks(data, out.map((o) => ({ id: o.id, ...o.data })));
    const status: Status = approved && !warnings.length ? "Approved" : statusFor(warnings);
    const created = new Date(now.getTime() - (ROWS.length - i) * 3_600_000).toISOString();
    out.push({
      id: `seed-${i + 1}`, fileName: `${number.toLowerCase()}.pdf`, fileType: "application/pdf",
      data, status, warnings, provider: "Gemini", processingMs: ms, createdAt: created,
      approvedAt: status === "Approved" ? created : undefined, seed: true,
    });
  });
  return out;
}
