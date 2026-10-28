"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge, btnPrimary, Card, ErrorState, Loading, PageHeader, SyntheticBadge } from "@/components/ui";
import { api, ApiError, type DatasetSummary, type Integration, type PipelineConfig, type Run } from "@/lib/api";
import { useApi } from "@/lib/hooks";

export function NewRunView() {
  const router = useRouter();
  const datasets = useApi<DatasetSummary[]>("/datasets");
  const presets = useApi<PipelineConfig[]>("/pipelines/presets");
  const integrations = useApi<Integration[]>("/integrations");
  const [datasetId, setDatasetId] = useState("demo-ja-v1");
  const [selected, setSelected] = useState<string[]>(["baseline", "improved"]);
  const [label, setLabel] = useState("");
  const [latency, setLatency] = useState(2000);
  const [custom, setCustom] = useState("");
  const [allowExternal, setAllowExternal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiError | null>(null);

  const llm = integrations.data?.find((i) => i.name.startsWith("LLM provider"));
  const toggle = (id: string) =>
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= 4 ? s : [...s, id]));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    let customCfgs: unknown[] = [];
    if (custom.trim()) {
      try {
        const parsed = JSON.parse(custom);
        customCfgs = Array.isArray(parsed) ? parsed : [parsed];
      } catch (ex) {
        setErr(new ApiError(0, `Custom configuration is not valid JSON: ${(ex as Error).message}`));
        return;
      }
    }
    setBusy(true);
    try {
      const run = await api<Run>("/evaluations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset_id: datasetId,
          pipelines: [...selected, ...customCfgs],
          label: label || null,
          latency_threshold_ms: latency,
          allow_external_providers: allowExternal,
        }),
      });
      router.push(`/runs?id=${run.id}`);
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex : new ApiError(0, String(ex)));
      setBusy(false);
    }
  };

  if (datasets.loading || presets.loading) return <Loading />;
  if (datasets.error) return <ErrorState error={datasets.error} onRetry={datasets.reload} />;
  if (presets.error) return <ErrorState error={presets.error} onRetry={presets.reload} />;
  const ds = datasets.data?.find((d) => d.id === datasetId);

  return (
    <>
      <PageHeader title="New evaluation" subtitle="All selected pipelines run on exactly the same questions and dataset version. Runs are deterministic in demo mode." />
      <form onSubmit={submit} className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="flex flex-col gap-6">
          <Card title="1 · Dataset">
            <label className="block text-sm">
              <span className="text-xs text-muted">Dataset</span>
              <select className="mt-1 block w-full rounded-md border border-border bg-surface px-2 py-1.5" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
                {datasets.data?.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.id} v{d.version})</option>)}
              </select>
            </label>
            {ds && (
              <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-ink-2">
                <SyntheticBadge synthetic={ds.synthetic} /> {ds.n_documents} documents · {ds.n_questions} questions ({ds.n_unanswerable} unanswerable)
              </p>
            )}
          </Card>
          <Card title={`2 · Pipelines (${selected.length}/4 selected)`}>
            <fieldset>
              <legend className="sr-only">Pipeline presets</legend>
              <div className="grid gap-2 md:grid-cols-2">
                {presets.data?.map((p) => (
                  <label key={p.id} className={`flex cursor-pointer gap-3 rounded-md border p-3 text-sm ${selected.includes(p.id) ? "border-accent bg-accent-soft" : "border-border hover:bg-surface-2"}`}>
                    <input type="checkbox" className="mt-1" checked={selected.includes(p.id)} onChange={() => toggle(p.id)} disabled={!selected.includes(p.id) && selected.length >= 4} />
                    <span>
                      <span className="font-medium">{p.name}</span> <code className="text-xs text-muted">{p.id}</code>
                      <span className="mt-1 block text-xs text-ink-2">{p.description}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            <details className="mt-4">
              <summary className="cursor-pointer text-sm text-accent">Advanced: add a custom pipeline configuration (JSON)</summary>
              <p className="mt-2 text-xs text-ink-2">Paste one config object or an array. It is validated by the API (Pydantic); see a preset under Configuration for the schema. Set <code>generation.provider</code> to <code>&quot;llm&quot;</code> to use a configured LLM.</p>
              <textarea className="mt-2 h-40 w-full rounded-md border border-border bg-surface p-2 font-mono text-xs" value={custom} onChange={(e) => setCustom(e.target.value)}
                placeholder='{"id": "bm25-overlap", "name": "BM25 with overlap", "chunking": {"strategy": "fixed", "chunk_size": 200, "overlap": 50}}' aria-label="Custom pipeline JSON" />
            </details>
          </Card>
        </div>
        <div className="flex flex-col gap-6">
          <Card title="3 · Run settings">
            <label className="block text-sm"><span className="text-xs text-muted">Label (optional)</span>
              <input className="mt-1 block w-full rounded-md border border-border bg-surface px-2 py-1.5" value={label} maxLength={200} onChange={(e) => setLabel(e.target.value)} placeholder="e.g. tokenizer ablation" />
            </label>
            <label className="mt-3 block text-sm"><span className="text-xs text-muted">Excessive-latency threshold (ms)</span>
              <input type="number" min={1} className="mt-1 block w-full rounded-md border border-border bg-surface px-2 py-1.5" value={latency} onChange={(e) => setLatency(Number(e.target.value))} />
            </label>
            <label className={`mt-4 flex gap-2 text-sm ${llm?.enabled ? "" : "opacity-60"}`}>
              <input type="checkbox" checked={allowExternal} disabled={!llm?.enabled} onChange={(e) => setAllowExternal(e.target.checked)} />
              <span>Allow sending questions and document text to the configured external provider
                <span className="block text-xs text-muted">{llm?.enabled ? llm.detail : "Unavailable: no LLM provider is configured (see Settings)."}</span>
              </span>
            </label>
          </Card>
          <div className="rounded-lg border border-border bg-surface p-4 text-xs text-ink-2">
            <p className="mb-2 font-medium text-ink">Safeguards</p>
            <ul className="list-disc space-y-1 pl-4">
              <li>Max 4 pipelines per run, one run at a time.</li>
              <li>External calls require the opt-in above and are capped per run.</li>
              <li>Presets use no paid APIs. <Badge tone="warn">DEMO</Badge> generators are labelled everywhere.</li>
            </ul>
          </div>
          {err && <ErrorState error={err} />}
          <button type="submit" className={btnPrimary} disabled={busy || (selected.length === 0 && !custom.trim())}>
            {busy ? "Starting…" : "Start evaluation"}
          </button>
        </div>
      </form>
    </>
  );
}
