"use client";

import Link from "next/link";
import { GroupedBars, TrendLines } from "@/components/charts";
import { MetricTable } from "@/components/metric-table";
import { RunSampleButton } from "@/components/run-sample-button";
import { Badge, Card, EmptyState, ErrorState, LinkButton, Loading, MockBadge, PageHeader, Stat, StatusBadge, Td, Th } from "@/components/ui";
import type { Dashboard } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { dateTime, ms, pct } from "@/lib/format";

export function OverviewView() {
  const { data, error, loading, reload } = useApi<Dashboard>("/dashboard", {
    pollMs: 2000,
    until: (d) => d.active_runs === 0,
  });

  return (
    <>
      <PageHeader
        title="Overview"
        subtitle="Kensa AI compares retrieval-augmented generation (RAG) pipelines on Japanese documents and explains where and why they fail."
        actions={<><LinkButton href="/runs/new">Configure evaluation</LinkButton><RunSampleButton /></>}
      />
      {loading && <Loading />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && <OverviewBody d={data} />}
    </>
  );
}

function OverviewBody({ d }: { d: Dashboard }) {
  const latest = d.latest_run;
  const S = latest?.summary?.pipelines;
  const ids = latest?.pipeline_ids ?? [];
  const names = Object.fromEntries((latest?.pipelines ?? []).map((p) => [p.id, p.name]));

  return (
    <div className="flex flex-col gap-6">
      {d.mode === "demo" && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-warn/30 bg-warn-soft px-4 py-3 text-sm text-warn">
          <MockBadge />
          <span>
            No LLM provider is configured. Retrieval, metrics and error analysis run for real; answers come from a deterministic
            extractive generator and are labelled as such. <Link className="underline" href="/settings">Integration status</Link>
          </span>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Evaluation runs" value={d.total_runs} hint={`${d.completed_runs} completed · ${d.failed_runs} failed`} />
        <Stat label="Question × pipeline results" value={d.evaluated_results} hint="stored per-question records" />
        <Stat label="Distinct questions evaluated" value={d.distinct_questions} />
        <Stat label="Latest run duration" value={latest ? ms(latest.duration_ms) : "N/A"} hint={latest ? dateTime(latest.finished_at) : "no completed run yet"} />
      </div>

      {!latest || !S ? (
        <EmptyState
          title="No evaluation results yet"
          action={<RunSampleButton center label="Run the sample evaluation (≈2 s, no API key)" />}
        >
          The sample evaluation runs a baseline BM25 pipeline (A) and a hybrid pipeline with reranking and abstention (B)
          on 41 annotated questions over 5 synthetic Japanese documents. Nothing is sent to external services.
        </EmptyState>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2 text-sm text-ink-2">
            <span>Latest completed run</span>
            <Link href={`/runs?id=${latest.id}`} className="font-mono text-accent underline">{latest.id}</Link>
            <span>·</span>
            <span>{latest.label ?? "unlabelled"}</span>
            <Badge tone="accent">{latest.dataset_id} v{latest.dataset_version}</Badge>
            <span className="ml-auto flex gap-2">
              <LinkButton href={`/compare?run=${latest.id}`}>Compare pipelines</LinkButton>
              <LinkButton href={`/errors?run=${latest.id}`} primary>Inspect errors</LinkButton>
            </span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {ids.map((id) => (
              <div key={id} className="rounded-lg border border-border bg-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold">{names[id]}</span>
                  {S[id].is_mock && <Badge tone="warn">DEMO</Badge>}
                </div>
                <dl className="mt-3 grid grid-cols-2 gap-y-2 text-xs">
                  <dt className="text-muted">Answer accuracy</dt><dd className="text-right text-base font-semibold tabular-nums">{pct(S[id].answer_accuracy)}</dd>
                  <dt className="text-muted">Recall@3</dt><dd className="text-right tabular-nums">{pct(S[id].recall_at_3)}</dd>
                  <dt className="text-muted">Abstention acc.</dt><dd className="text-right tabular-nums">{pct(S[id].abstention_accuracy)}</dd>
                  <dt className="text-muted">Citation precision</dt><dd className="text-right tabular-nums">{pct(S[id].citation_precision)}</dd>
                  <dt className="text-muted">Latency p50</dt><dd className="text-right tabular-nums">{ms(S[id].latency.p50_ms)}</dd>
                  <dt className="text-muted">Cost / query</dt><dd className="text-right tabular-nums">{S[id].cost_per_query_usd === null ? "N/A" : `$${S[id].cost_per_query_usd}`}</dd>
                </dl>
              </div>
            ))}
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card title="Key metrics — latest run">
              <GroupedBars
                pipelineIds={ids}
                names={names}
                rows={[
                  ["Recall@3", "recall_at_3"], ["MRR", "mrr"], ["Answer acc.", "answer_accuracy"],
                  ["Citation prec.", "citation_precision"], ["Abstention acc.", "abstention_accuracy"],
                ].map(([label, k]) => ({ label, ...Object.fromEntries(ids.map((id) => [id, (S[id] as unknown as Record<string, number | null>)[k]])) }))}
              />
            </Card>
            <Card title="Answer accuracy across runs">
              {d.trend.length < 2 ? (
                <EmptyState title="Run at least two evaluations to see a trend">
                  Each point is one stored run. Deterministic pipelines give identical accuracy on repeated runs.
                </EmptyState>
              ) : (
                <TrendLines
                  pipelineIds={ids}
                  rows={d.trend.map((t, i) => ({ label: `#${i + 1}`, ...Object.fromEntries(ids.map((id) => [id, t.pipelines[id]?.answer_accuracy ?? null])) }))}
                />
              )}
            </Card>
          </div>

          <Card title="All metrics — latest run">
            <MetricTable summary={S} pipelineIds={ids} />
          </Card>
        </>
      )}

      <Card title="Recent evaluation runs" actions={<Link href="/runs" className="text-xs text-accent underline">All runs</Link>}>
        {d.recent_runs.length === 0 ? (
          <p className="text-sm text-muted">No runs yet.</p>
        ) : (
          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[560px] border-collapse">
              <thead><tr><Th>Run</Th><Th>Label</Th><Th>Status</Th><Th>Pipelines</Th><Th>Created</Th></tr></thead>
              <tbody>
                {d.recent_runs.map((r) => (
                  <tr key={r.id}>
                    <Td><Link className="font-mono text-accent underline" href={`/runs?id=${r.id}`}>{r.id}</Link></Td>
                    <Td>{r.label ?? <span className="text-muted">—</span>}</Td>
                    <Td><StatusBadge status={r.status} /></Td>
                    <Td className="text-xs">{r.pipeline_ids.join(", ")}</Td>
                    <Td className="text-xs text-ink-2">{dateTime(r.created_at)}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
