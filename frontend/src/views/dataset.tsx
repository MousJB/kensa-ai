"use client";

import { useMemo, useRef, useState } from "react";
import { Badge, btnPrimary, btnSecondary, Card, ErrorState, Loading, PageHeader, SyntheticBadge, Td, Th } from "@/components/ui";
import { api, ApiError, downloadUrl, type DatasetDetail, type DatasetSummary, type ValidationReport } from "@/lib/api";
import { label } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export function DatasetView() {
  const list = useApi<DatasetSummary[]>("/datasets");
  const [id, setId] = useState("demo-ja-v1");
  const detail = useApi<DatasetDetail>(`/datasets/${id}`);
  return (
    <>
      <PageHeader title="Dataset explorer" subtitle="Inspect documents, questions, reference answers and annotated evidence. Import your own JSON/JSONL dataset."
        actions={<a className={btnSecondary} href={downloadUrl(`/datasets/${id}/export`)}>Download as JSON</a>} />
      {list.error && <ErrorState error={list.error} onRetry={list.reload} />}
      <div className="mb-6 flex flex-wrap gap-2">
        {list.data?.map((d) => (
          <button key={d.id} onClick={() => setId(d.id)} aria-pressed={d.id === id}
            className={`rounded-md border px-3 py-2 text-left text-sm ${d.id === id ? "border-accent bg-accent-soft" : "border-border bg-surface hover:bg-surface-2"}`}>
            <span className="font-medium">{d.id}</span> <span className="text-xs text-muted">v{d.version}</span>
            <span className="mt-0.5 flex gap-1"><SyntheticBadge synthetic={d.synthetic} />{d.builtin ? <Badge>built-in</Badge> : <Badge>imported</Badge>}</span>
          </button>
        ))}
      </div>
      {detail.loading && <Loading />}
      {detail.error && <ErrorState error={detail.error} />}
      {detail.data && <DatasetBody d={detail.data} onDeleted={() => { setId("demo-ja-v1"); list.reload(); }} />}
      <ImportPanel onImported={(newId) => { list.reload(); setId(newId); }} />
    </>
  );
}

function DatasetBody({ d, onDeleted }: { d: DatasetDetail; onDeleted: () => void }) {
  const [doc, setDoc] = useState(d.documents[0]?.id);
  const [cat, setCat] = useState("");
  const [focus, setFocus] = useState<string | null>(null);
  const qs = d.questions.filter((q) => !cat || q.categories.includes(cat));
  const current = d.documents.find((x) => x.id === doc) ?? d.documents[0];
  const spans = useMemo(() => {
    const all = d.questions.flatMap((q) => q.evidence_spans.filter((s) => s.doc_id === current?.id).map((s) => ({ ...s, qid: q.id })));
    return all.sort((a, b) => a.start - b.start);
  }, [d, current]);

  const del = async () => {
    if (!confirm(`Delete imported dataset ${d.id}?`)) return;
    await api(`/datasets/${d.id}`, { method: "DELETE" });
    onDeleted();
  };

  return (
    <div className="flex flex-col gap-6">
      <Card title={d.name} actions={!d.summary.builtin ? <button className="text-xs text-bad underline" onClick={del}>Delete dataset</button> : undefined}>
        <p className="text-sm text-ink-2">{d.description}</p>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          <SyntheticBadge synthetic={d.synthetic} />
          <Badge>{d.summary.n_documents} documents</Badge>
          <Badge>{d.summary.n_questions} questions</Badge>
          <Badge tone="warn">{d.summary.n_unanswerable} unanswerable</Badge>
          <Badge>hash {d.summary.content_hash}</Badge>
        </div>
        <p className="mt-2 text-xs text-muted">License: {d.license}</p>
        <div className="mt-3 flex flex-wrap gap-1">
          {Object.entries(d.summary.categories).map(([c, n]) => (
            <button key={c} onClick={() => setCat(cat === c ? "" : c)} aria-pressed={cat === c} className={`rounded border px-2 py-0.5 text-xs ${cat === c ? "border-accent bg-accent-soft text-accent" : "border-border text-ink-2 hover:bg-surface-2"}`}>
              {label(c)} · {n}
            </button>
          ))}
        </div>
      </Card>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Documents">
          <div className="mb-3 flex flex-wrap gap-1">
            {d.documents.map((x) => (
              <button key={x.id} onClick={() => setDoc(x.id)} aria-pressed={x.id === current?.id} className={`rounded px-2 py-1 text-xs ${x.id === current?.id ? "bg-accent text-white dark:text-black" : "bg-surface-2 text-ink-2"}`}>{x.title}</button>
            ))}
          </div>
          {current && <DocText text={current.text} spans={spans} focus={focus} />}
          <p className="mt-2 text-xs text-muted">Highlighted = annotated evidence spans (hover to see the question id).</p>
        </Card>
        <Card title={`Questions${cat ? ` · ${label(cat)}` : ""} (${qs.length})`}>
          <div className="max-h-[640px] overflow-auto">
            <table className="w-full border-collapse">
              <thead className="sticky top-0 bg-surface"><tr><Th>ID</Th><Th>Question / reference</Th><Th>Evidence</Th></tr></thead>
              <tbody>
                {qs.map((q) => (
                  <tr key={q.id} onMouseEnter={() => setFocus(q.id)} onMouseLeave={() => setFocus(null)} className="hover:bg-surface-2">
                    <Td className="font-mono text-xs">{q.id}</Td>
                    <Td>
                      <span className="ja block" lang="ja">{q.question}</span>
                      <span className="ja block text-xs text-ink-2" lang="ja">→ {q.reference_answer}</span>
                      <span className="mt-1 flex flex-wrap gap-1">{!q.answerable && <Badge tone="warn">unanswerable</Badge>}{q.categories.filter((c) => c !== "unanswerable").map((c) => <Badge key={c}>{label(c)}</Badge>)}</span>
                      {q.notes && <span className="mt-1 block text-[11px] text-muted">Note: {q.notes}</span>}
                    </Td>
                    <Td className="text-xs text-ink-2">
                      {q.evidence_spans.map((s, i) => (
                        <button key={i} className="block text-left text-accent underline" onClick={() => { setDoc(s.doc_id); setFocus(q.id); }}>{s.doc_id} › {s.section}</button>
                      ))}
                      {q.evidence_spans.length === 0 && "—"}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
}

function DocText({ text, spans, focus }: { text: string; spans: { start: number; end: number; qid: string }[]; focus: string | null }) {
  const parts: React.ReactNode[] = [];
  let pos = 0;
  spans.forEach((s, i) => {
    if (s.start < pos) return; // overlapping annotations: show the first
    parts.push(text.slice(pos, s.start));
    parts.push(
      <mark key={i} title={s.qid} className={`rounded px-0.5 text-ink ${focus === s.qid ? "bg-warn-soft outline outline-2 outline-warn" : "bg-good-soft"}`}>{text.slice(s.start, s.end)}</mark>,
    );
    pos = s.end;
  });
  parts.push(text.slice(pos));
  return <pre className="ja max-h-[600px] overflow-auto whitespace-pre-wrap rounded-md bg-surface-2 p-3 font-sans text-sm" lang="ja">{parts}</pre>;
}

function ImportPanel({ onImported }: { onImported: (id: string) => void }) {
  const ref = useRef<HTMLInputElement>(null);
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState<string | null>(null);

  const send = async (path: "validate" | "import") => {
    const f = ref.current?.files?.[0];
    if (!f) { setErr(new ApiError(0, "Choose a .json or .jsonl file first.")); return; }
    setBusy(true); setErr(null); setOk(null);
    const fd = new FormData();
    fd.append("file", f);
    try {
      const r = await api<ValidationReport>(`/datasets/${path}`, { method: "POST", body: fd });
      setReport(r);
      if (path === "import" && r.dataset) { setOk(`Imported ${r.dataset.id}.`); onImported(r.dataset.id); }
    } catch (e) {
      const ae = e instanceof ApiError ? e : new ApiError(0, String(e));
      if (ae.status === 422) {
        setReport({ valid: false, errors: ae.details.length ? ae.details : [ae.message], warnings: [], dataset: null });
      } else setErr(ae);
    } finally { setBusy(false); }
  };

  return (
    <Card title="Import a dataset" className="mt-6">
      <p className="text-sm text-ink-2">Upload a JSON file (same shape as “Download as JSON”) or JSONL with one record per line (<code>{'{"type": "dataset" | "document" | "question", ...}'}</code>). Max 2 MB. Files are parsed as data only — nothing is executed. Evidence quotes must be exact substrings of the document text. See <code>docs/dataset-schema.md</code>.</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <input ref={ref} type="file" accept=".json,.jsonl,application/json" className="text-sm" aria-label="Dataset file" onChange={() => { setReport(null); setOk(null); }} />
        <button className={btnSecondary} disabled={busy} onClick={() => send("validate")}>Validate</button>
        <button className={btnPrimary} disabled={busy} onClick={() => send("import")}>Validate & import</button>
      </div>
      {err && <div className="mt-3"><ErrorState error={err} /></div>}
      {ok && <p className="mt-3 text-sm text-good" role="status">✓ {ok}</p>}
      {report && (
        <div className="mt-3 text-sm" role="status">
          {report.valid ? <p className="text-good">✓ Valid: {report.dataset?.n_documents} documents, {report.dataset?.n_questions} questions.</p> : <p className="text-bad">✕ Invalid dataset ({report.errors.length} errors)</p>}
          {report.errors.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-bad">{report.errors.slice(0, 50).map((e) => <li key={e}>{e}</li>)}</ul>}
          {report.warnings.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-warn">{report.warnings.slice(0, 20).map((e) => <li key={e}>{e}</li>)}</ul>}
        </div>
      )}
    </Card>
  );
}
