import type { Provider, Status } from "@/lib/schema";
import { cn } from "@/lib/utils";

const STATUS_STYLE: Record<Status, string> = {
  Processed: "bg-success-bg text-success",
  "Needs review": "bg-warning-bg text-warning",
  Approved: "bg-foreground text-background",
};

export function StatusBadge({ status, className }: { status: Status; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        STATUS_STYLE[status],
        className,
      )}
    >
      {status}
    </span>
  );
}

export function confidenceLevel(c: number | null | undefined) {
  if (c === null || c === undefined) return null;
  if (c >= 0.85) return { label: "High", cls: "text-success border-success/40" };
  if (c >= 0.6) return { label: "Medium", cls: "text-warning border-warning/40" };
  return { label: "Low", cls: "text-destructive border-destructive/40" };
}

/** How sure the AI was about one field. Hidden when the field is empty. */
export function ConfidenceBadge({ value }: { value: number | null | undefined }) {
  const lvl = confidenceLevel(value);
  if (!lvl) return null;
  return (
    <span
      className={cn("rounded border px-1.5 text-[11px] leading-4 font-medium tabular", lvl.cls)}
      title={`AI confidence: ${Math.round((value ?? 0) * 100)}%`}
    >
      {lvl.label} {Math.round((value ?? 0) * 100)}%
    </span>
  );
}

export function ProviderLabel({ provider, model }: { provider: Provider; model?: string }) {
  const text = provider === "Precomputed sample" ? "Precomputed sample (no API key set)" : `Processed with ${provider}`;
  return (
    <span className="text-xs text-muted-foreground" title={model && model !== "none" ? model : undefined}>
      {text}
    </span>
  );
}
