export const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "N/A" : `${(v * 100).toFixed(digits)}%`;

export const num = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined ? "N/A" : v.toFixed(digits);

export const ms = (v: number | null | undefined) =>
  v === null || v === undefined ? "N/A" : v >= 1000 ? `${(v / 1000).toFixed(2)} s` : `${v.toFixed(1)} ms`;

export const usd = (v: number | null | undefined) =>
  v === null || v === undefined ? "N/A" : `$${v < 0.01 ? v.toFixed(5) : v.toFixed(3)}`;

export const dateTime = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" }) : "—";

export const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];

export const seriesColor = (pipelineIds: string[], id: string) => SERIES[Math.max(0, pipelineIds.indexOf(id)) % SERIES.length];

export const label = (slug: string) => slug.replace(/_/g, " ");
