"use client";

import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export interface BarDatum {
  name: string;
  value: number;
}

const compact = (n: number) =>
  n.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });

/** One-series horizontal bar chart: one colour, values printed at the bar end, hover tooltip, table fallback. */
export function BarListChart({
  title,
  data,
  currency,
  caption,
}: {
  title: string;
  data: BarDatum[];
  currency: string;
  caption?: string;
}) {
  const full = (n: number) =>
    `${currency} ${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const height = Math.max(160, data.length * 36 + 24);

  return (
    <figure className="space-y-3 rounded-xl border bg-card p-5">
      <figcaption>
        <h2 className="font-medium">{title}</h2>
        {caption && <p className="text-xs text-muted-foreground">{caption}</p>}
      </figcaption>
      {data.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted-foreground">No spend to show yet. Process an invoice first.</p>
      ) : (
        <div style={{ height }} role="img" aria-label={`${title}: ${data.map((d) => `${d.name} ${full(d.value)}`).join(", ")}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ top: 0, right: 56, bottom: 0, left: 0 }} barCategoryGap={8}>
              <CartesianGrid horizontal={false} stroke="var(--border)" strokeDasharray="0" />
              <XAxis type="number" hide domain={[0, "dataMax"]} />
              <YAxis
                type="category"
                dataKey="name"
                width={150}
                tickLine={false}
                axisLine={false}
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                tickFormatter={(v: string) => (v.length > 22 ? `${v.slice(0, 21)}…` : v)}
              />
              <Tooltip
                cursor={{ fill: "var(--muted)" }}
                formatter={(v) => [full(Number(v)), "Spend"]}
                contentStyle={{
                  background: "var(--popover)",
                  border: "1px solid var(--border)",
                  borderRadius: 6,
                  color: "var(--popover-foreground)",
                  fontSize: 12,
                }}
                labelStyle={{ color: "var(--popover-foreground)", fontWeight: 500 }}
                itemStyle={{ color: "var(--popover-foreground)" }}
              />
              <Bar dataKey="value" fill="var(--chart-1)" radius={[0, 4, 4, 0]} maxBarSize={22} isAnimationActive={false}>
                <LabelList
                  dataKey="value"
                  position="right"
                  formatter={(v) => compact(Number(v))}
                  style={{ fill: "var(--foreground)", fontSize: 12 }}
                />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {data.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-xs text-muted-foreground hover:text-foreground">Show as table</summary>
          <table className="mt-2 w-full">
            <tbody className="divide-y">
              {data.map((d) => (
                <tr key={d.name}>
                  <td className="py-1">{d.name}</td>
                  <td className="py-1 text-right tabular">{full(d.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </figure>
  );
}

/** Spend per month as columns: one series, values on hover, table fallback. */
export function MonthlyChart({ data, currency }: { data: BarDatum[]; currency: string }) {
  const full = (n: number) =>
    `${currency} ${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  return (
    <figure className="space-y-3 rounded-xl border bg-card p-5">
      <figcaption>
        <h2 className="font-medium">Is spend going up?</h2>
        <p className="text-xs text-muted-foreground">Invoice totals by invoice month, {currency}</p>
      </figcaption>
      {data.length === 0 ? (
        <p className="py-10 text-center text-sm text-muted-foreground">No dated invoices yet.</p>
      ) : (
        <div className="h-56" role="img" aria-label={`Spend by month: ${data.map((d) => `${d.name} ${full(d.value)}`).join(", ")}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 20, right: 4, bottom: 0, left: 4 }} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke="var(--border)" />
              <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
              <YAxis hide />
              <Tooltip
                cursor={{ fill: "var(--muted)" }}
                formatter={(v) => [full(Number(v)), "Spend"]}
                contentStyle={{
                  background: "var(--popover)",
                  border: "1px solid var(--border)",
                  borderRadius: 6,
                  color: "var(--popover-foreground)",
                  fontSize: 12,
                }}
                labelStyle={{ color: "var(--popover-foreground)", fontWeight: 500 }}
                itemStyle={{ color: "var(--popover-foreground)" }}
              />
              <Bar dataKey="value" fill="var(--chart-1)" radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={false}>
                <LabelList dataKey="value" position="top" formatter={(v) => compact(Number(v))} style={{ fill: "var(--foreground)", fontSize: 12 }} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </figure>
  );
}
