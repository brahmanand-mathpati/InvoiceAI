import { AlertTriangle } from "lucide-react";
import Image from "next/image";

const FIELDS: [string, string, number][] = [
  ["Vendor", "Copperleaf Office Supplies", 97],
  ["Invoice no.", "COS-7781", 96],
  ["Invoice date", "2026-11-20", 95],
  ["Total", "USD 880.30", 97],
];

/**
 * The landing page's picture of the product: the real sample invoice, the form the AI fills from
 * it, and the check that catches its wrong total. Plays once on load.
 */
export function HeroPreview() {
  return (
    <div className="relative mx-auto max-w-4xl pb-6 sm:pb-0">
      <div className="relative w-full overflow-hidden rounded-md border bg-white shadow-[0_3px_9px_rgba(0,0,0,0.07)] sm:w-[68%]">
        <Image
          src="/samples/copperleaf-hero.png"
          alt="Sample invoice from Copperleaf Office Supplies"
          width={910}
          height={642}
          priority
          className="w-full"
        />
        {/* The printed total line, 78% down this crop of the page. */}
        <span
          aria-hidden
          className="hero-mark absolute top-[74.5%] left-[62%] h-[7%] w-[32%] rounded-sm border-2 border-warning bg-warning/10"
        />
      </div>

      <div className="relative -mt-10 ml-6 rounded-md border bg-card p-4 shadow-[0_3px_9px_rgba(0,0,0,0.07)] sm:absolute sm:top-10 sm:right-0 sm:mt-0 sm:ml-0 sm:w-[42%]">
        <p className="mb-3 text-[15px] font-medium">Invoice details</p>
        <dl className="grid grid-cols-2 gap-2">
          {FIELDS.map(([k, v, c], i) => (
            <div
              key={k}
              className={`hero-step rounded-sm border px-2.5 py-2 ${k === "Total" ? "border-warning" : ""}`}
              style={{ animationDelay: `${300 + i * 140}ms` }}
            >
              <dt className="flex items-center justify-between gap-1 text-[11px] text-muted-foreground">
                {k}
                <span className="font-mono text-[10px] text-success tabular">{c}%</span>
              </dt>
              <dd className="mt-0.5 truncate text-sm font-medium">{v}</dd>
            </div>
          ))}
        </dl>
        <p
          className="hero-step mt-3 flex items-start gap-1.5 rounded-sm bg-warning-bg px-2 py-1.5 text-xs text-warning"
          style={{ animationDelay: "1000ms" }}
        >
          <AlertTriangle className="mt-px size-3.5 shrink-0" aria-hidden />
          773.00 + 77.30 tax = 850.30, but the total says 880.30.
        </p>
      </div>
    </div>
  );
}
