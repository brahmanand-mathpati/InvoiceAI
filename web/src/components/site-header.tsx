"use client";

import { Moon, Sun } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTheme } from "next-themes";
import { TrySampleButton } from "@/components/try-sample-button";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { MANUAL_MINUTES, timeSavedMinutes, useHydrated, useInvoices } from "@/lib/store";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/invoices", label: "Invoices" },
  { href: "/dashboard", label: "Dashboard" },
];

function formatSaved(min: number) {
  if (min < 60) return `${Math.round(min)} min`;
  return `${(min / 60).toFixed(1)} h`;
}

export function SiteHeader() {
  const path = usePathname();
  const invoices = useInvoices();
  const hydrated = useHydrated();
  const { resolvedTheme, setTheme } = useTheme();
  const saved = timeSavedMinutes(invoices);

  return (
    <header className="sticky top-0 z-30 border-b bg-background">
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4 sm:gap-8 sm:px-6">
        <Link href="/" className="flex items-center gap-2 text-[17px] font-semibold tracking-tight">
          <svg viewBox="0 0 20 20" className="size-5" aria-hidden>
            <path d="M4 2h9l3 3v13H4z" fill="none" stroke="currentColor" strokeWidth="1.6" />
            <path d="M7 8h6M7 11h6M7 14h3" stroke="currentColor" strokeWidth="1.6" />
            <rect x="11" y="13" width="7" height="5" rx="1" fill="var(--brand)" />
          </svg>
          <span className="hidden sm:inline">InvoiceAI</span>
          <span className="sr-only sm:hidden">InvoiceAI home</span>
        </Link>
        <nav className="flex items-center gap-1 text-[15px]" aria-label="Main">
          {NAV.map((n) => {
            const active = path.startsWith(n.href) || (n.href === "/invoices" && path.startsWith("/review"));
            return (
              <Link
                key={n.href}
                href={n.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative px-2.5 py-2 text-foreground/75 transition-colors hover:text-foreground",
                  active &&
                    "font-medium text-foreground after:absolute after:inset-x-2.5 after:-bottom-[13px] after:h-0.5 after:bg-foreground",
                )}
              >
                {n.label}
              </Link>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          {hydrated && (
            <Tooltip>
              <TooltipTrigger render={<span className="mr-2 hidden items-center gap-1.5 lg:flex" />}>
                <span className="label-mono">Time saved</span>
                <span className="chip-mono">{formatSaved(saved)}</span>
              </TooltipTrigger>
              <TooltipContent className="max-w-60">
                Estimate: {MANUAL_MINUTES} minutes to type one invoice by hand, minus the time the AI took, over{" "}
                {invoices.length} invoices.
              </TooltipContent>
            </Tooltip>
          )}
          <Button
            variant="ghost"
            size="icon"
            aria-label={!hydrated ? "Toggle theme" : resolvedTheme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
          >
            <Sun className="hidden size-4 dark:block" />
            <Moon className="size-4 dark:hidden" />
          </Button>
          <TrySampleButton size="lg" className="hidden h-9 px-3.5 text-[15px] sm:inline-flex" />
          <Button
            size="lg"
            variant="secondary"
            className={cn("h-9 px-3.5 text-[15px]", path.startsWith("/upload") && "ring-2 ring-brand ring-offset-2 ring-offset-background")}
            nativeButton={false}
            render={<Link href="/upload" />}
          >
            Upload
          </Button>
        </div>
      </div>
    </header>
  );
}
