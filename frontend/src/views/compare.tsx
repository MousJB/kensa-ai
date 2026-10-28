"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { GroupedBars } from "@/components/charts";
import { MetricTable } from "@/components/metric-table";
import { RunPicker } from "@/components/run-picker";
import { RunSampleButton } from "@/components/run-sample-button";
import { Card, EmptyState, ErrorState, Loading, MockBadge, PageHeader, Swatch, Td, Th } from "@/components/ui";
import type { PipelineSummary, Run, Taxonomy } from "@/lib/api";
import { label, ms, pct, seriesColor } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export function CompareView() {
  const sp = useSearchParams();
  const runs = useApi<Run[]>("/evaluations?limit=200");
  const completed = (runs.data ?? []).filter((r) => r.status === "completed");
  const runId = sp.get("run") ?? completed[0]?.id ?? null;
  const run = completed.find((r) => r.id === runId) ?? null;
  const tax = useApi<Taxonomy>("/taxonomy");

  return (
    <>
      <PageHeader title="Pipeline comparison" subtitle="Same questions, same dataset version, different configurations. Differences below come from the recorded per-question results of one run."
        actions={completed.length > 0 && runId ? <RunPicker runs={completed} current={runId} base="/compare" /> : undefined} />
      {runs.loading && <Loading />}
      {runs.error && <ErrorState error={runs.error} onRetry={runs.reload} />}
      {runs.data && completed.length === 0 && <EmptyState title="No completed runs to compare" action={<RunSampleButton center />}>Run the sample evaluation first.</EmptyState>}
      {runs.data && runId && !run && completed.length > 0 && <ErrorState error={new Error(`Run ${runId} not found or not completed.`)} />}
      {run?.summary && <CompareBody run={run} S={run.summary.pipelines} tax={tax.data} />}
    </>
  );
}

function CompareBody({ run, S, tax }: { run: Run; S: Record<string, PipelineSummary>; tax: Taxonomy | null }) {
  const ids = run.pipeline_ids;
  const names = Object.fromEntries(run.pipelines.map((p) => [p.id, p.name]));
  const val = (id: string, k: string) => (S[id] as unknown as Record<string, number | null>)[k];
  const group = (pairs: [string, string][]) => pairs.map(([l, k]) => ({ label: l, ...Object.fromEntries(ids.map((id) => [id, val(id, k)])) }));
  const cats = Array.from(new Set(ids.flatMap((id) => Object.keys(S[id].by_category))));
  const pw = run.summary?.pairwise;
  const errCats = Object.keys(tax?.error_categories ?? {}).filter((c) => ids.some((id) => S[id].error_counts[c]));

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap gap-3 text-sm">
        {ids.map((id) => (
          <span key={id} className="inline-flex items-center gap-2 rounded-md border border-border bg-surface px-3 py-1.5">
            <Swatch color={seriesColor(ids, id)} /> <b>{id}</b> <span className="text-ink-2">{names[id]}</span> {S[id].is_mock && <MockBadge />}
          </span>
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-3">
        <Card title="Retrieval"><GroupedBars pipelineIds={ids} names={names} height={240} rows={group([["Recall@1", "recall_at_1"], ["Recall@3", "recall_at_3"], ["MRR", "mrr"], ["nDCG@5", "ndcg_at_5"]])} /></Card>
        <Card title="Answer quality"><GroupedBars pipelineIds={ids} names={names} height={240} rows={group([["Answer acc.", "answer_accuracy"], ["Overall acc.", "overall_accuracy"], ["Key facts", "key_fact_recall"], ["Char F1", "char_f1"]])} /></Card>
        <Card title="Grounding & abstention"><GroupedBars pipelineIds={ids} names={names} height={240} rows={group([["Cit. precision", "citation_precision"], ["Cit. hit", "citation_hit_rate"], ["Abstain acc.", "abstention_accuracy"], ["False abstain", "false_abstention_rate"]])} /></Card>
      </div>
      <p className="-mt-3 text-xs text-muted">All bars share one 0–100% scale (MRR, nDCG and char F1 are 0–1). False abstention rate: lower is better.</p>

      {pw && (
        <Card title={`Per-question outcome: ${pw.a} vs ${pw.b} (${run.settings.question_ids.length} questions)`}>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {[["both_correct", "Both correct"], [`only_${pw.a}`, `Only ${pw.a} correct`], [`only_${pw.b}`, `Only ${pw.b} correct`], ["both_wrong", "Both wrong"]].map(([k, l]) => (
              <div key={k} className="rounded-md border border-border p-3">
                <div className="text-xs text-muted">{l}</div>
                <div className="text-2xl font-semibold tabular-nums">{pw[k]}</div>
              </div>
            ))}
          </div>
          <p className="mt-2 text-xs text-muted">
            Disagreements are the most informative cases. <Link className="text-accent underline" href={`/errors?run=${run.id}&only=disagree`}>Inspect them in error analysis →</Link>
          </p>
        </Card>
      )}

      <Card title="Overall accuracy by question category">
        <GroupedBars layout="vertical" pipelineIds={ids} names={names} height={Math.max(260, cats.length * 44)}
          rows={cats.map((c) => ({ label: `${label(c)} (n=${S[ids[0]].by_category[c]?.n_questions ?? 0})`, ...Object.fromEntries(ids.map((id) => [id, S[id].by_category[c]?.overall_accuracy ?? null])) }))} />
        <div className="relative mt-4 overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse">
            <thead><tr><Th>Category</Th><Th className="text-right">n</Th>{ids.map((id) => <Th key={id} className="text-right">{id} acc. / R@3</Th>)}</tr></thead>
            <tbody>
              {cats.map((c) => (
                <tr key={c}>
                  <Td><span className="font-medium">{label(c)}</span><span className="block text-xs text-muted">{tax?.question_categories[c]}</span></Td>
                  <Td className="text-right tabular-nums">{S[ids[0]].by_category[c]?.n_questions}</Td>
                  {ids.map((id) => <Td key={id} className="text-right tabular-nums">{pct(S[id].by_category[c]?.overall_accuracy)} / {pct(S[id].by_category[c]?.recall_at_3)}</Td>)}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-muted">Small categories (n &lt; 5) are anecdotal; do not read percentage differences there as significant.</p>
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Error findings by category">
          <div className="relative overflow-x-auto">
            <table className="w-full border-collapse">
              <thead><tr><Th>Category</Th>{ids.map((id) => <Th key={id} className="text-right">{id}</Th>)}</tr></thead>
              <tbody>
                {errCats.map((c) => (
                  <tr key={c}>
                    <Td><Link className="text-accent underline" href={`/errors?run=${run.id}&error=${c}`}>{label(c)}</Link><span className="block text-xs text-muted">{tax?.error_categories[c]}</span></Td>
                    {ids.map((id) => <Td key={id} className="text-right tabular-nums">{S[id].error_counts[c] ?? 0}</Td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title="Latency & cost">
          <div className="relative overflow-x-auto">
            <table className="w-full border-collapse">
              <thead><tr><Th>Pipeline</Th><Th className="text-right">Index</Th><Th className="text-right">Mean</Th><Th className="text-right">p50</Th><Th className="text-right">p95</Th><Th className="text-right">Tokens in/out</Th><Th className="text-right">Cost/query</Th></tr></thead>
              <tbody>
                {ids.map((id) => (
                  <tr key={id}>
                    <Td>{id}</Td>
                    <Td className="text-right tabular-nums">{ms(S[id].index_ms)}</Td>
                    <Td className="text-right tabular-nums">{ms(S[id].latency.mean_ms)}</Td>
                    <Td className="text-right tabular-nums">{ms(S[id].latency.p50_ms)}</Td>
                    <Td className="text-right tabular-nums">{ms(S[id].latency.p95_ms)}</Td>
                    <Td className="text-right tabular-nums">{S[id].input_tokens === null ? "N/A" : `${S[id].input_tokens}/${S[id].output_tokens}`}</Td>
                    <Td className="text-right tabular-nums">{S[id].cost_per_query_usd === null ? "N/A" : `$${S[id].cost_per_query_usd!.toFixed(5)}`}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-xs text-muted">Wall-clock, in-process, one pass. Token usage and cost are N/A unless a real provider reports usage and prices are configured — they are never estimated.</p>
        </Card>
      </div>

      <Card title="Full metric table"><MetricTable summary={S} pipelineIds={ids} /></Card>
    </div>
  );
}
