"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import { RunPicker } from "@/components/run-picker";
import { RunSampleButton } from "@/components/run-sample-button";
import { Badge, Card, EmptyState, ErrorState, Loading, MockBadge, PageHeader, Swatch, Verdict } from "@/components/ui";
import type { FullResult, QuestionAnalysis, ResultRowCompact, Retrieved, Run, Taxonomy } from "@/lib/api";
import { label, ms, num, pct, seriesColor, usd } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export function ErrorsView() {
  const sp = useSearchParams();
  const runs = useApi<Run[]>("/evaluations?limit=200");
  const completed = (runs.data ?? []).filter((r) => r.status === "completed");
  const runId = sp.get("run") ?? completed[0]?.id ?? null;
  const run = completed.find((r) => r.id === runId) ?? null;
  return (
    <>
      <PageHeader title="Error analysis" subtitle="One question, every pipeline, side by side: what was retrieved, what was answered, which checks failed — and a clearly separated hypothesis about why."
        actions={completed.length > 0 && runId ? <RunPicker runs={completed} current={runId} base="/errors" /> : undefined} />
      {runs.loading && <Loading />}
      {runs.error && <ErrorState error={runs.error} onRetry={runs.reload} />}
      {runs.data && completed.length === 0 && <EmptyState title="No completed runs yet" action={<RunSampleButton center />}>Run the sample evaluation to inspect real recorded failures.</EmptyState>}
      {run && <ErrorsBody run={run} />}
    </>
  );
}

function ErrorsBody({ run }: { run: Run }) {
  const sp = useSearchParams();
  const router = useRouter();
  const results = useApi<ResultRowCompact[]>(`/evaluations/${run.id}/results`);
  const tax = useApi<Taxonomy>("/taxonomy");
  const [errFilter, setErrFilter] = useState(sp.get("error") ?? "");
  const [catFilter, setCatFilter] = useState("");
  const [only, setOnly] = useState(sp.get("only") ?? "");
  const ids = run.pipeline_ids;

  const questions = useMemo(() => {
    const m = new Map<string, { id: string; question: string; categories: string[]; rows: Record<string, ResultRowCompact> }>();
    for (const r of results.data ?? []) {
      const q = m.get(r.question_id) ?? { id: r.question_id, question: r.question, categories: r.categories, rows: {} };
      q.rows[r.pipeline_id] = r;
      m.set(r.question_id, q);
    }
    return [...m.values()].filter((q) => {
      const rows = Object.values(q.rows);
      if (errFilter && !rows.some((r) => r.error_categories.includes(errFilter))) return false;
      if (catFilter && !q.categories.includes(catFilter)) return false;
      if (only === "disagree" && new Set(rows.map((r) => r.answer_correct)).size < 2) return false;
      if (only === "failed" && rows.every((r) => r.answer_correct)) return false;
      return true;
    });
  }, [results.data, errFilter, catFilter, only]);

  const selected = sp.get("q") ?? questions[0]?.id ?? null;
  const go = (q: string) => {
    const p = new URLSearchParams(sp.toString());
    p.set("run", run.id);
    p.set("q", q);
    router.push(`/errors?${p}`, { scroll: false });
  };
  const sel = "w-full rounded-md border border-border bg-surface px-2 py-1 text-sm";

  return (
    <div className="grid gap-6 lg:grid-cols-[300px_1fr]">
      <aside className="flex flex-col gap-3 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:self-start">
        <div className="grid grid-cols-1 gap-2 rounded-lg border border-border bg-surface p-3">
          <label className="text-xs text-muted">Error category
            <select className={sel} value={errFilter} onChange={(e) => setErrFilter(e.target.value)}>
              <option value="">Any</option>
              {Object.keys(tax.data?.error_categories ?? {}).map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          <label className="text-xs text-muted">Question category
            <select className={sel} value={catFilter} onChange={(e) => setCatFilter(e.target.value)}>
              <option value="">Any</option>
              {Object.keys(tax.data?.question_categories ?? {}).map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          <label className="text-xs text-muted">Show
            <select className={sel} value={only} onChange={(e) => setOnly(e.target.value)}>
              <option value="">All questions</option>
              <option value="failed">At least one pipeline wrong</option>
              <option value="disagree">Pipelines disagree</option>
            </select>
          </label>
        </div>
        <div className="min-h-0 overflow-y-auto rounded-lg border border-border bg-surface" role="list" aria-label="Questions">
          {results.loading && <Loading />}
          {results.error && <ErrorState error={results.error} />}
          {results.data && questions.length === 0 && <p className="p-4 text-sm text-muted">No questions match.</p>}
          {questions.map((q) => (
            <button key={q.id} role="listitem" onClick={() => go(q.id)} aria-current={q.id === selected ? "true" : undefined}
              className={`block w-full border-b border-border px-3 py-2 text-left text-sm last:border-0 ${q.id === selected ? "bg-accent-soft" : "hover:bg-surface-2"}`}>
              <span className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-muted">{q.id}</span>
                <span className="flex gap-1">
                  {ids.map((id) => {
                    const r = q.rows[id];
                    return r ? (
                      <span key={id} title={`${id}: ${r.answer_correct ? "correct" : r.primary_error ?? "incorrect"}`}
                        className={`inline-flex h-5 min-w-5 items-center justify-center gap-0.5 rounded px-1 text-[10px] font-semibold ${r.answer_correct ? "bg-good-soft text-good" : "bg-bad-soft text-bad"}`}>
                        <Swatch color={seriesColor(ids, id)} />{r.answer_correct ? "✓" : "✕"}
                      </span>
                    ) : null;
                  })}
                </span>
              </span>
              <span className="ja mt-0.5 line-clamp-2 block text-ink">{q.question}</span>
            </button>
          ))}
        </div>
        <p className="text-xs text-muted">{questions.length} questions · coloured square = pipeline, ✓/✕ = answer outcome</p>
      </aside>
      <div className="min-w-0">{selected ? <QuestionDetail runId={run.id} qid={selected} ids={ids} onNav={go} /> : <EmptyState title="Select a question" />}</div>
    </div>
  );
}

function QuestionDetail({ runId, qid, ids, onNav }: { runId: string; qid: string; ids: string[]; onNav: (q: string) => void }) {
  const { data, error, loading } = useApi<QuestionAnalysis>(`/evaluations/${runId}/questions/${qid}`);
  if (loading) return <Loading />;
  if (error) return <ErrorState error={error} />;
  if (!data) return null;
  return (
    <div className="flex flex-col gap-4">
      <Card title={<span className="flex items-center gap-2"><span className="font-mono text-muted">{data.question_id}</span>{data.answerable ? <Badge>answerable</Badge> : <Badge tone="warn">unanswerable — should abstain</Badge>}</span>}
        actions={<span className="flex gap-2 text-xs">
          <button className="text-accent underline disabled:opacity-40" disabled={!data.prev_question_id} onClick={() => data.prev_question_id && onNav(data.prev_question_id)}>← prev</button>
          <button className="text-accent underline disabled:opacity-40" disabled={!data.next_question_id} onClick={() => data.next_question_id && onNav(data.next_question_id)}>next →</button>
        </span>}>
        <p className="ja text-lg font-medium" lang="ja">{data.question}</p>
        <div className="mt-2 flex flex-wrap gap-1">{data.categories.map((c) => <Badge key={c}>{label(c)}</Badge>)}</div>
        <dl className="mt-4 grid gap-4 md:grid-cols-2">
          <div>
            <dt className="text-xs font-medium text-muted">Reference answer</dt>
            <dd className="ja mt-1 text-sm" lang="ja">{data.reference_answer}</dd>
            {data.key_facts.length > 0 && (
              <dd className="mt-2 text-xs text-ink-2">Key facts required (any alternative): {data.key_facts.map((alts, i) => <code key={i} className="mr-1 rounded bg-surface-2 px-1">{alts.join(" | ")}</code>)}</dd>
            )}
          </div>
          <div>
            <dt className="text-xs font-medium text-muted">Expected supporting passage</dt>
            {data.evidence.length === 0 && <dd className="mt-1 text-sm text-muted">None — the corpus does not contain the answer.</dd>}
            {data.evidence.map((e, i) => (
              <dd key={i} className="mt-1 rounded-md border border-border bg-surface-2 p-2 text-sm">
                <div className="mb-1 text-xs text-muted">{e.doc_title ?? e.doc_id} › {e.section ?? "—"} · chars {e.start}–{e.end}</div>
                <span className="ja" lang="ja"><span className="text-muted">…{e.context_before}</span><mark className="rounded bg-good-soft px-0.5 text-ink">{e.quote}</mark><span className="text-muted">{e.context_after}…</span></span>
              </dd>
            ))}
            <dd className="mt-1 text-[11px] text-muted">Source locations are sections and character offsets; the synthetic Markdown documents have no page numbers.</dd>
          </div>
        </dl>
      </Card>
      <div className={`grid gap-4 ${data.results.length > 1 ? "xl:grid-cols-2" : ""}`}>
        {data.results.map((r) => <PipelineColumn key={r.pipeline_id} r={r} ids={ids} answerable={data.answerable} />)}
      </div>
    </div>
  );
}

function PipelineColumn({ r, ids, answerable }: { r: FullResult; ids: string[]; answerable: boolean }) {
  const s = r.scores;
  const source = new Set(r.source_chunk_ids);
  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-lg border border-border bg-surface p-4" aria-label={`Pipeline ${r.pipeline_id}`}>
      <header className="flex flex-wrap items-center gap-2">
        <Swatch color={seriesColor(ids, r.pipeline_id)} />
        <h3 className="text-sm font-semibold">{r.pipeline_id}</h3>
        <Verdict ok={s.answer_correct} okText={answerable ? "correct" : "correctly abstained"} badText={answerable ? "incorrect" : "failed to abstain"} />
        {r.abstained && <Badge>abstained</Badge>}
        {r.is_mock && <MockBadge />}
      </header>

      <div>
        <div className="text-xs font-medium text-muted">Answer {r.is_mock ? "(extractive demo generator)" : `(${r.provider} · ${r.model})`}</div>
        <p className="ja mt-1 rounded-md border border-border bg-surface-2 p-2 text-sm" lang="ja">{r.provider_error ? <span className="text-bad">{r.provider_error}</span> : r.answer}</p>
        <div className="mt-1 text-xs text-ink-2">Cites: {r.citations.length ? r.citations.map((c) => <code key={c} className="mr-1">{c}</code>) : "nothing"}</div>
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-3">
        <Metric k="Gold rank" v={answerable ? (s.gold_rank ?? "not retrieved") : "—"} />
        <Metric k="Recall@3" v={pct(s.recall_at_3)} />
        <Metric k="Key-fact recall" v={pct(s.key_fact_recall)} />
        <Metric k="Faithfulness (lexical)" v={pct(s.faithfulness)} />
        <Metric k="Citation supports evidence" v={s.citation_hit === null ? "N/A" : s.citation_hit ? "yes" : "no"} />
        <Metric k="Citation precision" v={pct(s.citation_precision)} />
        <Metric k="Evidence score" v={num(r.evidence_score, 2)} />
        <Metric k="Latency" v={`${ms(r.total_ms)}`} />
        <Metric k="Tokens / cost" v={r.input_tokens === null ? "N/A" : `${r.input_tokens}/${r.output_tokens} · ${usd(r.cost_usd)}`} />
      </dl>
      <p className="-mt-2 text-[11px] text-muted">retrieval {ms(r.retrieval_ms)} · rerank {ms(r.rerank_ms)} · generation {ms(r.generation_ms)}</p>

      <div>
        <div className="text-xs font-medium text-muted">Diagnosis</div>
        {r.errors.length === 0 ? (
          <p className="mt-1 text-sm text-good">No error findings for this question.</p>
        ) : (
          <ul className="mt-1 flex flex-col gap-2">
            {r.errors.map((e, i) => (
              <li key={i} className="rounded-md border border-border p-2 text-sm">
                <Badge tone={e.category === "evaluation_limitation" ? "warn" : "bad"}>{label(e.category)}</Badge>
                <div className="mt-1 text-xs"><span className="font-medium">Observed:</span>
                  <ul className="ja list-disc pl-4 text-ink-2">{e.observed.map((o, j) => <li key={j}>{o}</li>)}</ul>
                </div>
                {e.hypothesis && <p className="mt-1 text-xs italic text-ink-2"><span className="font-medium not-italic">Hypothesis (not verified):</span> {e.hypothesis}</p>}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <div className="text-xs font-medium text-muted">Query sent to retrieval</div>
        <p className="ja mt-1 font-mono text-xs" lang="ja">{r.query_text}{r.expansions.length > 0 && <span className="text-accent"> + expansions: {r.expansions.join(", ")}</span>}</p>
      </div>

      <div>
        <div className="text-xs font-medium text-muted">Retrieved passages (final ranking)</div>
        <ol className="mt-1 flex flex-col gap-1.5">
          {r.retrieved.length === 0 && <li className="text-sm text-muted">Nothing retrieved.</li>}
          {r.retrieved.map((x) => <Passage key={x.chunk_id} x={x} source={source.has(x.chunk_id)} />)}
        </ol>
      </div>
    </section>
  );
}

function Metric({ k, v }: { k: string; v: React.ReactNode }) {
  return <div className="flex justify-between gap-2 border-b border-border py-0.5"><dt className="text-muted">{k}</dt><dd className="text-right tabular-nums">{v}</dd></div>;
}

function Passage({ x, source }: { x: Retrieved; source: boolean }) {
  const [open, setOpen] = useState(x.relevant || source);
  return (
    <li className={`rounded-md border p-2 text-xs ${x.relevant ? "border-good/50 bg-good-soft/40" : "border-border"} ${x.in_context ? "" : "opacity-70"}`}>
      <button className="flex w-full flex-wrap items-center gap-1.5 text-left" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <span className="font-semibold tabular-nums">#{x.rank}</span>
        <code className="text-muted">{x.chunk_id}</code>
        <span className="text-ink-2">{x.doc_title} › {x.section ?? "—"}</span>
        {x.relevant && <Badge tone="good">✓ expected evidence</Badge>}
        {x.in_context && <Badge tone="accent">in context</Badge>}
        {x.cited && <Badge>cited</Badge>}
        {source && <Badge tone="warn">answer source</Badge>}
        <span className="ml-auto text-[10px] text-muted">
          {x.bm25_rank !== null && `bm25 #${x.bm25_rank} `}{x.vector_rank !== null && `vec #${x.vector_rank} `}{x.rerank_score !== null && `rerank ${x.rerank_score.toFixed(2)} `}score {x.score.toFixed(3)}
        </span>
      </button>
      {open ? <p className="ja mt-1 whitespace-pre-wrap text-ink" lang="ja">{x.text}</p> : <p className="ja mt-1 truncate text-ink-2" lang="ja">{x.text}</p>}
    </li>
  );
}
