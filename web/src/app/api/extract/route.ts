import { NextResponse } from "next/server";
import { z } from "zod";
import { runChecks, statusFor } from "@/lib/checks";
import { ExtractError, extractInvoice } from "@/lib/extract";
import { findSample } from "@/lib/samples";

export const maxDuration = 60;

/** Vercel functions accept request bodies up to 4.5 MB, so stay under it. */
const MAX_BYTES = 4 * 1024 * 1024;
const TYPES = new Set(["application/pdf", "image/jpeg", "image/png"]);

const Existing = z
  .array(z.object({ id: z.string(), vendor_name: z.string().nullable(), invoice_number: z.string().nullable() }))
  .catch([]);

function fail(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message } }, { status });
}

export async function POST(req: Request) {
  const started = Date.now();
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return fail(400, "BAD_REQUEST", "Send the invoice as multipart form data in a field called file.");
  }

  const file = form.get("file");
  if (!(file instanceof File)) return fail(400, "NO_FILE", "No file was attached.");
  const mimeType = file.type || (file.name.toLowerCase().endsWith(".pdf") ? "application/pdf" : "");
  if (!TYPES.has(mimeType)) {
    return fail(415, "BAD_TYPE", `${file.name} is not a PDF, JPG or PNG.`);
  }
  if (file.size === 0) return fail(400, "EMPTY", `${file.name} is empty.`);
  if (file.size > MAX_BYTES) {
    return fail(413, "TOO_BIG", `${file.name} is ${(file.size / 1048576).toFixed(1)} MB. The limit is 4 MB.`);
  }

  let existing: z.infer<typeof Existing> = [];
  try {
    existing = Existing.parse(JSON.parse(String(form.get("existing") ?? "[]")));
  } catch {
    existing = [];
  }
  const selfId = form.get("selfId") ? String(form.get("selfId")) : undefined;
  const sampleId = form.get("sampleId") ? String(form.get("sampleId")) : undefined;

  try {
    const result = await extractInvoice({
      bytes: Buffer.from(await file.arrayBuffer()),
      mimeType,
      name: file.name,
    });
    const warnings = runChecks(result.data, existing, selfId);
    return NextResponse.json({
      data: result.data,
      provider: result.provider,
      model: result.model,
      fallbackReason: result.fallbackReason,
      warnings,
      status: statusFor(warnings),
      processingMs: Date.now() - started,
    });
  } catch (err) {
    // With no key at all, the bundled samples still work from their stored answers.
    const sample = sampleId ? findSample(sampleId) : undefined;
    if (err instanceof ExtractError && err.code === "NO_KEY" && sample) {
      const warnings = runChecks(sample.data, existing, selfId);
      return NextResponse.json({
        data: sample.data,
        provider: "Precomputed sample",
        model: "none",
        warnings,
        status: statusFor(warnings),
        processingMs: Date.now() - started,
      });
    }
    if (err instanceof ExtractError) return fail(err.status, err.code, err.message);
    console.error("[extract] unexpected error", err);
    return fail(500, "SERVER", "Something went wrong on the server. Try again.");
  }
}
