import type { PipelineSummary } from "@/lib/api";
import { ms, num, pct, seriesColor, usd } from "@/lib/format";
import { MockBadge, Swatch, Td, Th } from "./ui";

type Fmt = "pct" | "num" | "ms" | "usd" | "int";
export const METRIC_ROWS: { key: string; label: string; fmt: Fmt; group: string; better: "high" | "low" | null; help: string }[] = [
  { key: "recall_at_1", label: "Recall@1", fmt: "pct", group: "Retrieval", better: "high", help: "Share of evidence spans in the top chunk" },
  { key: "recall_at_3", label: "Recall@3", fmt: "pct", group: "Retrieval", better: "high", help: "Share of evidence spans in the top 3 chunks" },
  { key: "recall_at_5", label: "Recall@5", fmt: "pct", group: "Retrieval", better: "high", help: "Share of evidence spans in the top 5 chunks" },
  { key: "mrr", label: "MRR", fmt: "num", group: "Retrieval", better: "high", help: "Mean of 1/rank of the first relevant chunk" },
  { key: "ndcg_at_5", label: "nDCG@5", fmt: "num", group: "Retrieval", better: "high", help: "Binary-relevance nDCG over the top 5" },
  { key: "answer_accuracy", label: "Answer accuracy", fmt: "pct", group: "Answer", better: "high", help: "Answerable questions with all key facts in the answer" },
  { key: "overall_accuracy", label: "Overall accuracy", fmt: "pct", group: "Answer", better: "high", help: "All questions; unanswerable count as correct when abstained" },
  { key: "key_fact_recall", label: "Key-fact recall", fmt: "pct", group: "Answer", better: "high", help: "Mean share of key facts present" },
  { key: "char_f1", label: "Char F1", fmt: "num", group: "Answer", better: "high", help: "Character-level F1 vs reference (soft signal)" },
  { key: "faithfulness", label: "Faithfulness (lexical)", fmt: "pct", group: "Grounding", better: "high", help: "Claims ≥80% bigram-contained in a context chunk" },
  { key: "citation_precision", label: "Citation precision", fmt: "pct", group: "Grounding", better: "high", help: "Cited chunks that cover evidence" },
  { key: "citation_hit_rate", label: "Citation hit rate", fmt: "pct", group: "Grounding", better: "high", help: "Answers citing at least one evidence chunk" },
  { key: "abstention_accuracy", label: "Abstention accuracy", fmt: "pct", group: "Abstention", better: "high", help: "Unanswerable questions where the system abstained" },
  { key: "false_abstention_rate", label: "False abstention rate", fmt: "pct", group: "Abstention", better: "low", help: "Answerable questions where the system abstained" },
];

export function fmt(v: unknown, f: Fmt): string {
  const n = typeof v === "number" ? v : null;
  if (f === "pct") return pct(n);
  if (f === "num") return num(n);
  if (f === "ms") return ms(n);
  if (f === "usd") return usd(n);
  return n === null ? "N/A" : String(n);
}

export function MetricTable({ summary, pipelineIds }: { summary: Record<string, PipelineSummary>; pipelineIds: string[] }) {
  const rows = [
    ...METRIC_ROWS,
    { key: "p50", label: "Latency p50", fmt: "ms" as Fmt, group: "Performance", better: "low" as const, help: "Median end-to-end latency (needs ≥5 samples)" },
    { key: "p95", label: "Latency p95", fmt: "ms" as Fmt, group: "Performance", better: "low" as const, help: "95th percentile (needs ≥20 samples)" },
    { key: "index_ms", label: "Index build", fmt: "ms" as Fmt, group: "Performance", better: null, help: "Chunking + indexing time for the corpus" },
    { key: "cost_per_query_usd", label: "Cost / query", fmt: "usd" as Fmt, group: "Performance", better: "low" as const, help: "Only when a provider reported token usage and prices are configured" },
  ];
  const value = (p: PipelineSummary, k: string) =>
    k === "p50" ? p.latency.p50_ms : k === "p95" ? p.latency.p95_ms : (p as unknown as Record<string, number | null>)[k];
  return (
    <div className="relative overflow-x-auto">
      <table className="w-full min-w-[520px] border-collapse">
        <thead>
          <tr>
            <Th>Metric</Th>
            {pipelineIds.map((id) => (
              <Th key={id} className="text-right">
                <span className="inline-flex items-center gap-1.5"><Swatch color={seriesColor(pipelineIds, id)} />{id}</span>
              </Th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => {
            const vals = pipelineIds.map((id) => value(summary[id], r.key));
            const nums = vals.filter((v): v is number => typeof v === "number");
            const best = r.better && nums.length > 1 && new Set(nums).size > 1 ? (r.better === "high" ? Math.max(...nums) : Math.min(...nums)) : null;
            return (
              <tr key={r.key} className={i > 0 && rows[i - 1].group !== r.group ? "border-t-2 border-border" : ""}>
                <Td>
                  <span className="font-medium text-ink">{r.label}</span>
                  <span className="block text-xs text-muted">{r.group} · {r.help}</span>
                </Td>
                {vals.map((v, j) => (
                  <Td key={pipelineIds[j]} className={`text-right tabular-nums ${best !== null && v === best ? "font-semibold text-ink" : "text-ink-2"}`}>
                    {fmt(v, r.fmt)}
                    {best !== null && v === best && <span className="sr-only"> (best)</span>}
                  </Td>
                ))}
              </tr>
            );
          })}
          <tr>
            <Td><span className="font-medium text-ink">Generator</span></Td>
            {pipelineIds.map((id) => (
              <Td key={id} className="text-right text-xs text-ink-2">
                <div>{summary[id].model}</div>
                {summary[id].is_mock && <div className="mt-1"><MockBadge /></div>}
              </Td>
            ))}
          </tr>
        </tbody>
      </table>
      <p className="mt-2 text-xs text-muted">Bold = better value among pipelines (no significance test; small sample).</p>
    </div>
  );
}
