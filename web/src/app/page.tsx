import Link from "next/link";
import { HeroPreview } from "@/components/hero-preview";
import { LiveCount, LiveStrip } from "@/components/live-stats";
import { TrySampleButton } from "@/components/try-sample-button";
import { Button } from "@/components/ui/button";

const STEPS: { title: string; text: string; out: string; tone?: "warn" }[] = [
  {
    title: "Read",
    text: "The file goes straight to Gemini, PDF or photo. If Gemini is out of free quota, Groq answers instead.",
    out: "Processed with Gemini · 6.2 s",
  },
  {
    title: "Extract",
    text: "Vendor, dates, terms, every line item with a category, subtotal, tax, total. Anything not printed stays empty.",
    out: '"due_date": null',
  },
  {
    title: "Check",
    text: "Plain code, not the AI, checks the sums, the required fields, the dates and duplicates.",
    out: "Possible duplicate: BLM-2041",
    tone: "warn",
  },
  {
    title: "Review",
    text: "You see the invoice next to the form, with the doubtful fields marked. Fix, approve, export.",
    out: "Approved · CSV · JSON",
  },
];

/** Breaks out of the page's centred column to run edge to edge. */
const FULL_BLEED = "relative left-1/2 w-screen -translate-x-1/2";

export default function Home() {
  return (
    <div className="-mt-8">
      <section className="rise space-y-7 pt-16 pb-14 text-center sm:pt-24">
        <LiveCount />
        <h1 className="mx-auto max-w-4xl text-5xl leading-[1.02] font-medium tracking-[-0.035em] sm:text-7xl">
          Invoices in. Checked data out.
        </h1>
        <p className="mx-auto max-w-xl text-lg text-muted-foreground">
          Drop in a PDF or a photo of an invoice. InvoiceAI reads it with Gemini, checks the maths in plain code, and
          only asks you about what does not add up.
        </p>
        <div className="flex flex-wrap justify-center gap-3">
          <TrySampleButton size="lg" className="h-11 px-5 text-base" />
          <Button
            size="lg"
            variant="secondary"
            className="h-11 px-5 text-base"
            nativeButton={false}
            render={<Link href="/upload" />}
          >
            Upload invoices
          </Button>
        </div>
      </section>

      <section aria-label="What the app does" className={`${FULL_BLEED} bg-muted`}>
        <div className="mx-auto max-w-6xl px-4 pt-12 pb-16 sm:px-6">
          <p className="mb-10 text-center font-mono text-base tracking-[0.06em] uppercase sm:text-lg">
            The AI reads. Plain code checks.
          </p>
          <HeroPreview />
        </div>
      </section>

      <div className={`${FULL_BLEED} bg-background`}>
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <LiveStrip />
        </div>
      </div>

      <section aria-labelledby="how" className="grid gap-10 py-20 lg:grid-cols-[18rem_1fr]">
        <div>
          <h2 id="how" className="text-3xl leading-tight font-medium tracking-[-0.025em]">
            What happens to an invoice
          </h2>
          <p className="mt-3 text-muted-foreground">Four steps, about ten seconds. You only step in when something is off.</p>
        </div>
        <ol className="grid border-t sm:grid-cols-2">
          {STEPS.map((s, i) => (
            <li key={s.title} className="flex flex-col gap-3 border-b py-6 sm:odd:border-r sm:odd:pr-8 sm:even:pl-8">
              <span className="label-mono">Step {String(i + 1).padStart(2, "0")}</span>
              <h3 className="text-xl font-medium tracking-tight">{s.title}</h3>
              <p className="flex-1 text-[15px] text-muted-foreground">{s.text}</p>
              <code
                className={
                  s.tone === "warn"
                    ? "self-start rounded-sm bg-warning-bg px-2 py-1 font-mono text-xs text-warning"
                    : "self-start rounded-sm border px-2 py-1 font-mono text-xs"
                }
              >
                {s.out}
              </code>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
