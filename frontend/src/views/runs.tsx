"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import { Markdown } from "@/components/markdown";
import { MetricTable } from "@/components/metric-table";
import { RunSampleButton } from "@/components/run-sample-button";
import {
  Badge, btnSecondary, Card, EmptyState, ErrorState, LinkButton, Loading, MockBadge, PageHeader, StatusBadge, Td, Th, Verdict,
} from "@/components/ui";
import { api, downloadUrl, type ResultRowCompact, type Run, type Taxonomy } from "@/lib/api";
import { dateTime, label, ms, pct } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export function RunsView() {
  const id = useSearchParams().get("id");
  return id ? <RunDetail id={id} /> : <RunList />;
}

function RunList() {
  const { data, error, loading, reload } = useApi<Run[]>("/evaluations?limit=200", { pollMs: 2000, until: (rs) => !rs.some((r) => r.status === "queued" || r.status === "running") });
  return (
    <>
      <PageHeader title="Evaluation runs" subtitle="Every run stores its dataset version, configuration fingerprint and per-question records, so runs can be compared and reproduced."
        actions={<><LinkButton href="/runs/new">New evaluation</LinkButton><RunSampleButton /></>} />
      {loading && <Loading />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && data.length === 0 && <EmptyState title="No runs yet" action={<RunSampleButton center />}>Start the sample evaluation to create the first run.</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[820px] border-collapse">
              <thead><tr><Th>Run</Th><Th>Label</Th><Th>Status</Th><Th>Dataset</Th><Th>Pipelines</Th><Th className="text-right">Answer acc. (per pipeline)</Th><Th>Fingerprint</Th><Th>Created</Th></tr></thead>
              <tbody>
                {data.map((r) => (
                  <tr key={r.id} className="hover:bg-surface-2">
                    <Td><Link className="font-mono text-accent underline" href={`/runs?id=${r.id}`}>{r.id}</Link></Td>
                    <Td>{r.label ?? <span className="text-muted">—</span>}</Td>
                    <Td><StatusBadge status={r.status} />{r.status === "running" && <span className="ml-1 text-xs text-muted">{r.progress}/{r.total}</span>}</Td>
                    <Td className="text-xs">{r.dataset_id} v{r.dataset_version}</Td>
                    <Td className="text-xs">{r.pipeline_ids.join(", ")}</Td>
                    <Td className="text-right text-xs tabular-nums">
                      {r.summary ? r.pipeline_ids.map((p) => `${p}: ${pct(r.summary!.pipelines[p]?.answer_accuracy)}`).join(" · ") : "—"}
                    </Td>
                    <Td className="font-mono text-xs text-muted" >{r.fingerprint}</Td>
                    <Td className="text-xs text-ink-2">{dateTime(r.created_at)}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-muted">Runs with the same fingerprint used the same dataset content, configurations and code version; their scores are identical by construction (only latency varies).</p>
        </Card>
      )}
    </>
  );
}

function RunDetail({ id }: { id: string }) {
  const router = useRouter();
  const run = useApi<Run>(`/evaluations/${id}`, { pollMs: 1000, until: (r) => r.status === "completed" || r.status === "failed" });
  const [tab, setTab] = useState<"results" | "report" | "config">("results");
  const r = run.data;

  const del = async () => {
    if (!confirm(`Delete run ${id} and all its results? This cannot be undone.`)) return;
    await api(`/evaluations/${id}`, { method: "DELETE" });
    router.push("/runs");
  };

  if (run.loading) return <Loading />;
  if (run.error) return <ErrorState error={run.error} onRetry={run.reload} />;
  if (!r) return null;
  const done = r.status === "completed";

  return (
    <>
      <PageHeader
        title={`Run ${r.id}`}
        subtitle={<>{r.label ?? "Unlabelled run"} · dataset <b>{r.dataset_id}</b> v{r.dataset_version} (hash <code>{r.dataset_hash}</code>) · fingerprint <code>{r.fingerprint}</code> · created {dateTime(r.created_at)}</>}
        actions={done ? (
          <>
            <a className={btnSecondary} href={downloadUrl(`/evaluations/${id}/export.json`)}>Export JSON</a>
            <a className={btnSecondary} href={downloadUrl(`/evaluations/${id}/export.csv`)}>Export CSV</a>
            <a className={btnSecondary} href={downloadUrl(`/evaluations/${id}/report.md?download=true`)}>Report (.md)</a>
            <LinkButton href={`/compare?run=${id}`}>Compare</LinkButton>
            <LinkButton href={`/errors?run=${id}`} primary>Error analysis</LinkButton>
          </>
        ) : undefined}
      />
      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
        <StatusBadge status={r.status} />
        {r.status !== "completed" && r.status !== "failed" && (
          <span className="flex items-center gap-2 text-ink-2">
            <progress className="h-2 w-40" max={r.total} value={r.progress} aria-label="Run progress" /> {r.progress}/{r.total}
          </span>
        )}
        {done && <span className="text-ink-2">Finished in {ms(r.duration_ms)} · {r.settings.question_ids.length} questions × {r.pipeline_ids.length} pipelines</span>}
        {done && r.summary && Object.values(r.summary.pipelines).some((p) => p.is_mock) && <MockBadge />}
        {(r.status === "completed" || r.status === "failed") && <button className="ml-auto text-xs text-bad underline" onClick={del}>Delete run</button>}
      </div>
      {r.status === "failed" && <ErrorState error={new Error(r.error ?? "Run failed")} />}
      {done && r.summary && (
        <div className="flex flex-col gap-6">
          <Card title="Summary metrics"><MetricTable summary={r.summary.pipelines} pipelineIds={r.pipeline_ids} /></Card>
          <div role="tablist" className="flex gap-1 border-b border-border">
            {(["results", "report", "config"] as const).map((t) => (
              <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
                className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === t ? "border-accent font-medium text-accent" : "border-transparent text-ink-2 hover:text-ink"}`}>
                {t === "results" ? "Per-question results" : t === "report" ? "Benchmark report" : "Configuration"}
              </button>
            ))}
          </div>
          {tab === "results" && <ResultsTable run={r} />}
          {tab === "report" && <ReportTab id={r.id} />}
          {tab === "config" && <ConfigTab run={r} />}
        </div>
      )}
    </>
  );
}

function ResultsTable({ run }: { run: Run }) {
  const tax = useApi<Taxonomy>("/taxonomy");
  const [pipeline, setPipeline] = useState("");
  const [qcat, setQcat] = useState("");
  const [ecat, setEcat] = useState("");
  const [correct, setCorrect] = useState("");
  const qs = new URLSearchParams();
  if (pipeline) qs.set("pipeline_id", pipeline);
  if (qcat) qs.set("question_category", qcat);
  if (ecat) qs.set("error_category", ecat);
  if (correct) qs.set("correct", correct);
  const res = useApi<ResultRowCompact[]>(`/evaluations/${run.id}/results?${qs}`);
  const select = "rounded-md border border-border bg-surface px-2 py-1 text-sm";
  return (
    <Card>
      <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Filters">
        <label className="text-xs text-muted">Pipeline<br />
          <select className={select} value={pipeline} onChange={(e) => setPipeline(e.target.value)}>
            <option value="">All</option>{run.pipeline_ids.map((p) => <option key={p}>{p}</option>)}
          </select></label>
        <label className="text-xs text-muted">Question category<br />
          <select className={select} value={qcat} onChange={(e) => setQcat(e.target.value)}>
            <option value="">All</option>{Object.keys(tax.data?.question_categories ?? {}).map((c) => <option key={c} value={c}>{label(c)}</option>)}
          </select></label>
        <label className="text-xs text-muted">Error category<br />
          <select className={select} value={ecat} onChange={(e) => setEcat(e.target.value)}>
            <option value="">All</option><option value="none">no error</option>
            {Object.keys(tax.data?.error_categories ?? {}).map((c) => <option key={c} value={c}>{label(c)}</option>)}
          </select></label>
        <label className="text-xs text-muted">Outcome<br />
          <select className={select} value={correct} onChange={(e) => setCorrect(e.target.value)}>
            <option value="">All</option><option value="true">correct</option><option value="false">incorrect</option>
          </select></label>
      </div>
      {res.loading && <Loading />}
      {res.error && <ErrorState error={res.error} />}
      {res.data && res.data.length === 0 && <p className="py-6 text-center text-sm text-muted">No results match these filters.</p>}
      {res.data && res.data.length > 0 && (
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[900px] border-collapse">
            <thead><tr><Th>Question</Th><Th>Pipeline</Th><Th>Outcome</Th><Th>Answer</Th><Th className="text-right">Gold rank</Th><Th>Primary error</Th><Th className="text-right">Latency</Th></tr></thead>
            <tbody>
              {res.data.map((x) => (
                <tr key={x.pipeline_id + x.question_id} className="hover:bg-surface-2">
                  <Td className="max-w-xs">
                    <Link className="text-accent underline" href={`/errors?run=${run.id}&q=${x.question_id}`}>{x.question_id}</Link>
                    <span className="ja block text-ink">{x.question}</span>
                    <span className="mt-1 flex flex-wrap gap-1">{x.categories.map((c) => <Badge key={c}>{label(c)}</Badge>)}</span>
                  </Td>
                  <Td className="text-xs">{x.pipeline_id}</Td>
                  <Td><Verdict ok={x.answer_correct} />{x.abstained && <div className="mt-1"><Badge>abstained</Badge></div>}</Td>
                  <Td className="ja max-w-sm text-xs text-ink-2">{x.answer}</Td>
                  <Td className="text-right tabular-nums">{x.answerable ? (x.gold_rank ?? "miss") : "—"}</Td>
                  <Td>{x.primary_error ? <Badge tone="bad">{label(x.primary_error)}</Badge> : <span className="text-xs text-muted">none</span>}</Td>
                  <Td className="text-right text-xs tabular-nums">{ms(x.total_ms)}</Td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-muted">{res.data.length} rows</p>
        </div>
      )}
    </Card>
  );
}

function ReportTab({ id }: { id: string }) {
  const rep = useApi<string>(`/evaluations/${id}/report.md`);
  return (
    <Card title="Benchmark report (generated from this run's stored results)" actions={<a className="text-xs text-accent underline" href={downloadUrl(`/evaluations/${id}/report.md?download=true`)}>Download .md</a>}>
      {rep.loading && <Loading />}
      {rep.error && <ErrorState error={rep.error} />}
      {rep.data && <Markdown source={rep.data} />}
    </Card>
  );
}

function ConfigTab({ run }: { run: Run }) {
  const json = useMemo(() => JSON.stringify({ pipelines: run.pipelines, settings: { ...run.settings, question_ids: `${run.settings.question_ids.length} ids` } }, null, 2), [run]);
  return (
    <Card title="Exact configuration recorded with this run">
      <pre className="max-h-[560px] overflow-auto rounded-md bg-surface-2 p-3 font-mono text-xs">{json}</pre>
    </Card>
  );
}
