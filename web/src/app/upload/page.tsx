"use client";

import { AlertCircle, CheckCircle2, FileUp, Loader2 } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRef, useState } from "react";
import { ProviderLabel, StatusBadge } from "@/components/badges";
import { Button } from "@/components/ui/button";
import {
  ACCEPT,
  MAX_MB,
  STEP_LABEL,
  checkFile,
  formatDuration,
  processFile,
  sampleFile,
  type Step,
} from "@/lib/process";
import { SAMPLES, samplePath, sampleThumb, type Sample } from "@/lib/samples";
import type { InvoiceRecord } from "@/lib/schema";
import { cn } from "@/lib/utils";

interface Job {
  key: string;
  name: string;
  step: Step;
  error?: string;
  record?: InvoiceRecord;
}

const ORDER: Step[] = ["uploading", "extracting", "checking", "done"];
/** Two files at a time, so a big drop does not hit the free tier's per-minute limit all at once. */
const CONCURRENCY = 2;

function StepTrail({ step }: { step: Step }) {
  const at = ORDER.indexOf(step);
  return (
    <ol className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs" aria-label="Progress">
      {ORDER.slice(0, 3).map((s, i) => {
        const done = at > i || step === "done";
        const active = at === i;
        return (
          <li
            key={s}
            className={cn(
              "flex items-center gap-1",
              done ? "text-foreground" : active ? "font-medium text-foreground" : "text-muted-foreground",
            )}
          >
            {active ? (
              <Loader2 className="size-3 animate-spin" aria-hidden />
            ) : (
              <span className={cn("size-1.5 rounded-full", done ? "bg-success" : "bg-border")} aria-hidden />
            )}
            {STEP_LABEL[s]}
          </li>
        );
      })}
    </ol>
  );
}

export default function UploadPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const busy = jobs.some((j) => j.step !== "done" && j.step !== "error");

  const patch = (key: string, p: Partial<Job>) =>
    setJobs((js) => js.map((j) => (j.key === key ? { ...j, ...p } : j)));

  async function runOne(key: string, getFile: () => Promise<File>, sample?: Sample) {
    try {
      const file = await getFile();
      const rec = await processFile(file, {
        sampleId: sample?.id,
        samplePath: sample ? samplePath(sample) : undefined,
        onStep: (step) => patch(key, { step }),
      });
      patch(key, { step: "done", record: rec });
    } catch (e) {
      patch(key, { step: "error", error: (e as Error).message });
    }
  }

  async function enqueue(items: { name: string; get: () => Promise<File>; sample?: Sample }[]) {
    const fresh = items.map((it) => ({ ...it, key: crypto.randomUUID() }));
    setJobs((js) => [...fresh.map((f) => ({ key: f.key, name: f.name, step: "queued" as Step })), ...js]);
    let next = 0;
    const worker = async () => {
      while (next < fresh.length) {
        const it = fresh[next++];
        await runOne(it.key, it.get, it.sample);
      }
    };
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, fresh.length) }, worker));
  }

  function addFiles(list: FileList | null) {
    if (!list?.length) return;
    const files = Array.from(list);
    const bad = files.map((f) => [f, checkFile(f)] as const).filter(([, p]) => p);
    if (bad.length) {
      setJobs((js) => [
        ...bad.map(([f, p]) => ({ key: crypto.randomUUID(), name: f.name, step: "error" as Step, error: p! })),
        ...js,
      ]);
    }
    const good = files.filter((f) => !checkFile(f));
    void enqueue(good.map((f) => ({ name: f.name, get: async () => f })));
  }

  const runSample = (s: Sample) =>
    enqueue([{ name: s.file, sample: s, get: () => sampleFile(samplePath(s), s.file, s.type) }]);

  return (
    <div className="space-y-10">
      <div className="rise">
        <h1 className="text-3xl font-medium tracking-[-0.025em]">Upload invoices</h1>
        <p className="mt-1 text-muted-foreground">
          PDF, JPG or PNG, up to {MAX_MB} MB each. Several files at once is fine.
        </p>
      </div>

      <div
        role="button"
        tabIndex={0}
        aria-label="Drop invoice files here, or press Enter to choose files"
        onClick={() => input.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), input.current?.click())}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          addFiles(e.dataTransfer.files);
        }}
        className={cn(
          "group flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-14 text-center transition-colors outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
          dragging ? "border-foreground bg-muted" : "border-input bg-card hover:border-foreground/50 hover:bg-muted/50",
        )}
      >
        <span className={cn("grid size-12 place-items-center rounded-full bg-brand text-brand-ink transition-transform", dragging && "-translate-y-1")}>
          <FileUp className="size-6" aria-hidden />
        </span>
        <p className="mt-1 font-medium">{dragging ? "Let go to start reading" : "Drop invoices here"}</p>
        <p className="text-sm text-muted-foreground">
          or <span className="font-medium text-foreground underline underline-offset-4">choose files</span>
        </p>
        <ul className="mt-2 flex gap-1.5" aria-label="Accepted file types">
          {["PDF", "JPG", "PNG", `max ${MAX_MB} MB`].map((t) => (
            <li key={t} className="chip-mono text-muted-foreground">
              {t}
            </li>
          ))}
        </ul>
        <input
          ref={input}
          type="file"
          multiple
          accept={[...ACCEPT, ".pdf", ".jpg", ".jpeg", ".png"].join(",")}
          className="sr-only"
          onChange={(e) => {
            addFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {jobs.length > 0 && (
        <section aria-labelledby="progress" className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h2 id="progress" className="font-semibold">
                {busy ? "Working…" : "This session"}
              </h2>
              <p className="text-sm text-muted-foreground tabular">
                {[
                  [jobs.filter((j) => j.record?.status === "Processed").length, "checked"],
                  [jobs.filter((j) => j.record?.status === "Needs review").length, "need review"],
                  [jobs.filter((j) => j.step === "error").length, "failed"],
                  [jobs.filter((j) => !j.record && j.step !== "error").length, "in progress"],
                ]
                  .filter(([n]) => n)
                  .map(([n, t]) => `${n} ${t}`)
                  .join(" · ")}
              </p>
            </div>
            {!busy && (
              <Button variant="outline" size="sm" nativeButton={false} render={<Link href="/invoices" />}>
                See all invoices
              </Button>
            )}
          </div>
          <ul className="divide-y rounded-xl border bg-card" aria-live="polite">
            {jobs.map((j) => (
              <li key={j.key} className="rise flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="min-w-0 space-y-1">
                  <p className="truncate text-sm font-medium">{j.name}</p>
                  {j.step === "error" ? (
                    <p className="flex items-start gap-1.5 text-sm text-destructive">
                      <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden />
                      {j.error}
                    </p>
                  ) : j.step === "done" && j.record ? (
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
                      <CheckCircle2 className="size-4 text-success" aria-hidden />
                      <span>
                        {j.record.data.vendor_name ?? "Unknown vendor"} · {formatDuration(j.record.processingMs)}
                      </span>
                      <ProviderLabel provider={j.record.provider} model={j.record.model} />
                    </p>
                  ) : j.step === "queued" ? (
                    <p className="text-xs text-muted-foreground">Waiting for a free slot…</p>
                  ) : (
                    <StepTrail step={j.step} />
                  )}
                  {j.record?.warnings.length ? (
                    <p className="text-sm text-warning">{j.record.warnings[0]}</p>
                  ) : null}
                </div>
                {j.record && (
                  <div className="flex shrink-0 items-center gap-3">
                    <StatusBadge status={j.record.status} />
                    <Button size="sm" nativeButton={false} render={<Link href={`/review/${j.record.id}`} />}>
                      Review
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="samples" id="samples" className="space-y-4">
        <div>
          <h2 id="samples" className="font-semibold">
            Or try a bundled sample
          </h2>
          <p className="text-sm text-muted-foreground">
            Made-up invoices. Two are built to be flagged. They work even without an API key, using stored answers.
          </p>
        </div>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {SAMPLES.map((s) => (
            <li key={s.id} className="flex flex-col overflow-hidden rounded-xl border bg-card transition-shadow hover:shadow-md">
              <Image
                src={sampleThumb(s)}
                alt={`Top of ${s.label}`}
                width={331}
                height={233}
                className="border-b bg-white"
              />
              <div className="flex flex-1 flex-col gap-1 p-3">
                <p className="text-sm font-medium">{s.label}</p>
                <p className="flex-1 text-xs text-muted-foreground">{s.note}</p>
                <Button size="sm" variant="outline" className="mt-2" onClick={() => runSample(s)}>
                  Process {s.file.endsWith(".png") ? "PNG" : "PDF"}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
