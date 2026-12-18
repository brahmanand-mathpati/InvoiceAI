"use client";

import { useSyncExternalStore } from "react";
import { runChecks, statusFor } from "./checks";
import type { InvoiceRecord } from "./schema";
import { seedInvoices } from "./seed";

const KEY = "invoiceai.invoices.v1";
const SEEDED = "invoiceai.seeded.v1";
const EVENT = "invoiceai:change";

/** Assumed minutes to type one invoice in by hand. Used for the "time saved" estimate. */
export const MANUAL_MINUTES = 5;

let cacheRaw: string | null = null;
let cache: InvoiceRecord[] = [];
const EMPTY: InvoiceRecord[] = [];

function read(): InvoiceRecord[] {
  if (typeof window === "undefined") return EMPTY;
  if (!localStorage.getItem(SEEDED)) {
    localStorage.setItem(SEEDED, "1");
    if (!localStorage.getItem(KEY)) localStorage.setItem(KEY, JSON.stringify(seedInvoices()));
  }
  const raw = localStorage.getItem(KEY) ?? "[]";
  if (raw !== cacheRaw) {
    cacheRaw = raw;
    try {
      cache = JSON.parse(raw) as InvoiceRecord[];
    } catch {
      cache = [];
    }
  }
  return cache;
}

function write(list: InvoiceRecord[]): { ok: true } | { ok: false; message: string } {
  try {
    localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    return { ok: false, message: "The browser's storage is full. Delete a few invoices or export and clear them." };
  }
  window.dispatchEvent(new Event(EVENT));
  return { ok: true };
}

function subscribe(cb: () => void) {
  window.addEventListener(EVENT, cb);
  window.addEventListener("storage", cb);
  return () => {
    window.removeEventListener(EVENT, cb);
    window.removeEventListener("storage", cb);
  };
}

/** All invoices, newest first. Re-renders on any change, also from other tabs. */
export function useInvoices(): InvoiceRecord[] {
  return useSyncExternalStore(subscribe, read, () => EMPTY);
}

/** False during server render and the first client render, so pages can show a skeleton. */
export function useHydrated(): boolean {
  return useSyncExternalStore(subscribe, () => true, () => false);
}

export const getInvoices = () => read();
export const getInvoice = (id: string) => read().find((r) => r.id === id);

export function addInvoice(rec: InvoiceRecord) {
  const res = write([rec, ...read()]);
  if (!res.ok && rec.preview?.startsWith("data:")) {
    // Try again without the stored preview: the data matters more than the picture.
    return write([{ ...rec, preview: undefined }, ...read()]);
  }
  return res;
}

export function updateInvoice(id: string, patch: Partial<InvoiceRecord>) {
  return write(read().map((r) => (r.id === id ? { ...r, ...patch } : r)));
}

export function deleteInvoices(ids: string[]) {
  const set = new Set(ids);
  return write(read().filter((r) => !set.has(r.id)));
}

/** Recompute warnings for one record against everything else (used after edits). */
export function recheck(rec: InvoiceRecord, all = read()) {
  const warnings = runChecks(rec.data, all.map((o) => ({ id: o.id, ...o.data })), rec.id);
  return { warnings, status: rec.status === "Approved" ? rec.status : statusFor(warnings) };
}

export const duplicateKeys = (all = read()) =>
  all.map((r) => ({ id: r.id, vendor_name: r.data.vendor_name, invoice_number: r.data.invoice_number }));

export function timeSavedMinutes(list: InvoiceRecord[]): number {
  return list.reduce((sum, r) => sum + Math.max(0, MANUAL_MINUTES - r.processingMs / 60000), 0);
}
