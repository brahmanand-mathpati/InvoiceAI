"use client";

import type { Extraction, InvoiceRecord, Provider, Status } from "./schema";
import { addInvoice, duplicateKeys } from "./store";

export const MAX_MB = 4;
export const ACCEPT = ["application/pdf", "image/jpeg", "image/png"];
/** Files smaller than this are kept (as a data URL) so the review page can show them later. */
const KEEP_PREVIEW_BYTES = 1.5 * 1024 * 1024;

export type Step = "queued" | "uploading" | "extracting" | "checking" | "done" | "error";
export const STEP_LABEL: Record<Step, string> = {
  queued: "Waiting",
  uploading: "Uploading file",
  extracting: "Reading with AI",
  checking: "Checking totals and duplicates",
  done: "Done",
  error: "Failed",
};

export interface ApiResult {
  data: Extraction;
  provider: Provider;
  model: string;
  fallbackReason?: string;
  warnings: string[];
  status: Status;
  processingMs: number;
}

export class FriendlyError extends Error {}

export function checkFile(file: File): string | null {
  const okType = ACCEPT.includes(file.type) || file.name.toLowerCase().endsWith(".pdf");
  if (!okType) return `${file.name}: only PDF, JPG and PNG files can be read.`;
  if (file.size > MAX_MB * 1024 * 1024) return `${file.name} is over ${MAX_MB} MB. Try a smaller scan or a PDF export.`;
  return null;
}

const toDataUrl = (file: Blob) =>
  new Promise<string>((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(r.error);
    r.readAsDataURL(file);
  });

/** Send one file to /api/extract. Reports real progress steps through onStep. */
export async function callExtract(
  file: File,
  opts: { sampleId?: string; selfId?: string; onStep?: (s: Step) => void } = {},
): Promise<ApiResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("existing", JSON.stringify(duplicateKeys()));
  if (opts.sampleId) form.append("sampleId", opts.sampleId);
  if (opts.selfId) form.append("selfId", opts.selfId);

  opts.onStep?.("uploading");
  // The upload itself is quick; once the body is sent the server is waiting on the AI.
  const timer = setTimeout(() => opts.onStep?.("extracting"), 400);
  let res: Response;
  try {
    res = await fetch("/api/extract", { method: "POST", body: form });
  } catch {
    throw new FriendlyError("Could not reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }
  opts.onStep?.("checking");
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const msg = body?.error?.message as string | undefined;
    if (res.status === 429) throw new FriendlyError(msg ?? "The free AI limit was reached. Wait a minute and try again.");
    throw new FriendlyError(msg ?? `The server answered ${res.status}. Try again.`);
  }
  return body as ApiResult;
}

export async function processFile(
  file: File,
  opts: { sampleId?: string; samplePath?: string; onStep?: (s: Step) => void } = {},
): Promise<InvoiceRecord> {
  const problem = checkFile(file);
  if (problem) throw new FriendlyError(problem);
  const result = await callExtract(file, opts);
  const preview =
    opts.samplePath ?? (file.size <= KEEP_PREVIEW_BYTES ? await toDataUrl(file).catch(() => undefined) : undefined);

  const rec: InvoiceRecord = {
    id: crypto.randomUUID(),
    fileName: file.name,
    fileType: file.type || "application/pdf",
    preview,
    data: result.data,
    status: result.status,
    warnings: result.warnings,
    provider: result.provider,
    model: result.model,
    processingMs: result.processingMs,
    createdAt: new Date().toISOString(),
    sampleId: opts.sampleId,
  };
  const saved = addInvoice(rec);
  if (!saved.ok) throw new FriendlyError(saved.message);
  opts.onStep?.("done");
  return rec;
}

/** Fetch a bundled sample from /public and turn it into a File, as if it was dropped in. */
export async function sampleFile(path: string, name: string, type: string): Promise<File> {
  const res = await fetch(path);
  if (!res.ok) throw new FriendlyError(`Could not load the sample file ${name}.`);
  return new File([await res.blob()], name, { type });
}

/** The original file of a saved record, for Re-extract. Null if it was too big to keep. */
export async function originalFile(rec: InvoiceRecord): Promise<File | null> {
  if (!rec.preview) return null;
  const res = await fetch(rec.preview);
  return new File([await res.blob()], rec.fileName, { type: rec.fileType });
}

export function formatDuration(ms: number): string {
  return ms < 60_000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms / 60000)} min`;
}
