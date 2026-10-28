"use client";

import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { pct, seriesColor } from "@/lib/format";

type Row = Record<string, string | number | null>;

const axis = { stroke: "var(--muted)", fontSize: 11, tickLine: false, axisLine: { stroke: "var(--border)" } };
const tooltipStyle = {
  contentStyle: { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 6, fontSize: 12, color: "var(--text)" },
  labelStyle: { color: "var(--text)", fontWeight: 600 },
  cursor: { fill: "var(--surface-2)" },
};
const fmtPct = (v: unknown) => (typeof v === "number" ? pct(v) : "N/A");

/** Grouped bars: one group per metric, one bar per pipeline (all metrics share a 0–100% axis). */
export function GroupedBars({ rows, pipelineIds, names, height = 280, layout = "horizontal" }: {
  rows: Row[]; pipelineIds: string[]; names: Record<string, string>; height?: number; layout?: "horizontal" | "vertical";
}) {
  const vertical = layout === "vertical";
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer>
        <BarChart data={rows} layout={vertical ? "vertical" : "horizontal"} margin={{ top: 8, right: 16, bottom: 4, left: vertical ? 8 : -8 }} barGap={2} barCategoryGap={vertical ? "22%" : "26%"}>
          <CartesianGrid stroke="var(--grid)" vertical={vertical} horizontal={!vertical} />
          {vertical ? (
            <>
              <XAxis type="number" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} {...axis} />
              <YAxis type="category" dataKey="label" width={150} {...axis} />
            </>
          ) : (
            <>
              <XAxis dataKey="label" interval={0} {...axis} />
              <YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} width={44} {...axis} />
            </>
          )}
          <Tooltip formatter={fmtPct} {...tooltipStyle} />
          <Legend wrapperStyle={{ fontSize: 12 }} iconType="square" iconSize={10} />
          {pipelineIds.map((id) => (
            <Bar key={id} dataKey={id} name={names[id] ?? id} fill={seriesColor(pipelineIds, id)} radius={vertical ? [0, 4, 4, 0] : [4, 4, 0, 0]} maxBarSize={22} stroke="var(--surface)" strokeWidth={1} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Answer accuracy per run over time, one line per pipeline id. */
export function TrendLines({ rows, pipelineIds, height = 220 }: { rows: Row[]; pipelineIds: string[]; height?: number }) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer>
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 4, left: -8 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis dataKey="label" {...axis} />
          <YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} width={44} {...axis} />
          <Tooltip formatter={fmtPct} {...tooltipStyle} cursor={{ stroke: "var(--muted)", strokeDasharray: "3 3" }} />
          <Legend wrapperStyle={{ fontSize: 12 }} iconType="plainline" />
          {pipelineIds.map((id) => (
            <Line key={id} type="linear" dataKey={id} stroke={seriesColor(pipelineIds, id)} strokeWidth={2} dot={{ r: 4, strokeWidth: 2, stroke: "var(--surface)" }} connectNulls isAnimationActive={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
