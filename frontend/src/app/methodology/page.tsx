import { Badge, Card, PageHeader } from "@/components/ui";

const METRICS: [string, string, string, string][] = [
  ["Recall@k", "Share of annotated evidence spans covered by the top-k retrieved chunks. A chunk covers a span if it contains ≥ 50% of the span's characters.", "Depends on chunk size: large chunks cover spans more easily. Compare pipelines with similar chunk sizes or read it together with answer metrics.", "deterministic"],
  ["MRR", "Mean over answerable questions of 1 / rank of the first relevant chunk (0 if none in the ranked list of 10).", "Only the first relevant chunk counts.", "deterministic"],
  ["nDCG@5", "Binary-relevance nDCG over the top 5; ideal ranking puts one relevant chunk per evidence span first.", "Binary relevance; no graded judgements.", "deterministic"],
  ["Answer accuracy", "Answerable question counted correct when every annotated key fact (any listed alternative) appears in the NFKC-normalized answer and the system did not abstain.", "Substring matching: can accept a fact from the wrong line (short numbers) and reject a correct paraphrase. Flagged as evaluation_limitation when detectable.", "deterministic"],
  ["Overall accuracy", "All questions; unanswerable questions count as correct only when the system abstained.", "Mixes two different behaviours; read with abstention metrics.", "deterministic"],
  ["Exact match / char F1", "Normalized exact match with the reference answer; SQuAD-style F1 over characters.", "Extractive answers are full sentences, so exact match is usually 0; char F1 is a soft secondary signal only.", "deterministic"],
  ["Faithfulness (lexical)", "Share of answer sentences whose character bigrams are ≥ 80% contained in a single context chunk.", "Surface overlap, not entailment. The extractive demo generator copies context, so it scores ~100% by construction; meaningful only for real LLM output.", "deterministic"],
  ["Citation precision / hit", "Share of cited chunks that cover evidence; whether at least one cited chunk does.", "A pipeline that cites every retrieved chunk gets high hit rate but low precision — both are shown.", "deterministic"],
  ["Abstention accuracy", "Share of unanswerable questions where the system abstained.", "Only 7 unanswerable questions in the demo set: one question = 14 points.", "deterministic"],
  ["False abstention rate", "Share of answerable questions where the system abstained (lower is better).", "Trade-off with abstention accuracy; both depend on the threshold.", "deterministic"],
  ["Latency p50 / p95", "Wall-clock time per question measured in-process (retrieval, rerank, generation). p50 needs ≥ 5 and p95 ≥ 20 samples, otherwise N/A.", "Single pass on one machine; includes Python overhead; not a load test.", "measured"],
  ["Cost per query", "(input tokens × input price + output tokens × output price) / 10⁶, only when the provider reports token usage and prices are configured.", "N/A in demo mode. Never estimated from text length.", "measured"],
];

export default function Page() {
  return (
    <>
      <PageHeader title="Benchmark methodology & limitations" subtitle="What is measured, how, and what the numbers do not show." />
      <div className="flex flex-col gap-6">
        <Card title="Evaluation protocol">
          <ol className="list-decimal space-y-2 pl-5 text-sm text-ink-2">
            <li>A run fixes one dataset version (content hash), 1–4 pipeline configurations and the code version; together they form the <b>run fingerprint</b>.</li>
            <li>Each pipeline chunks and indexes the same documents, then answers every question. Every retrieved chunk, rank, score, citation, answer, timing and error is stored per question.</li>
            <li>Metrics are computed by code from those records. No metric uses an LLM judge; all are marked <Badge>deterministic</Badge> or <Badge>measured</Badge>.</li>
            <li>Error categories are assigned by explicit rules; each finding separates <b>observed facts</b> from a <b>hypothesis</b> that is not verified.</li>
            <li>Same fingerprint ⇒ identical scores (tested); only latency varies between repeated runs.</li>
          </ol>
        </Card>
        <Card title="Metric definitions">
          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-sm">
              <thead><tr>{["Metric", "Definition", "Limitations", "Type"].map((h) => <th key={h} className="border-b border-border px-3 py-2 text-left text-xs font-medium text-muted">{h}</th>)}</tr></thead>
              <tbody>
                {METRICS.map(([m, d, l, t]) => (
                  <tr key={m}>
                    <td className="border-b border-border px-3 py-2 align-top font-medium">{m}</td>
                    <td className="border-b border-border px-3 py-2 align-top text-ink-2">{d}</td>
                    <td className="border-b border-border px-3 py-2 align-top text-ink-2">{l}</td>
                    <td className="border-b border-border px-3 py-2 align-top"><Badge tone={t === "measured" ? "accent" : "neutral"}>{t}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-xs text-muted">LLM-as-judge metrics (e.g. Ragas faithfulness) are not implemented in this MVP. If added, they must be labelled “model-judged” and validated against a human-annotated sample; they are not ground truth.</p>
        </Card>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Japanese-specific test categories">
            <ul className="space-y-1 text-sm text-ink-2">
              <li><b>orthographic_variant</b> — かみづまり/紙詰まり, プリンタ/プリンター, 引っ越し/引越し, full-width Ｅ０７.</li>
              <li><b>terminology_variant</b> — 暗証番号/パスワード, リモートワーク/在宅勤務, 年休/年次有給休暇, 保育園/保育所.</li>
              <li><b>date_era</b> — 2025年 in the question vs 令和7年 in the document.</li>
              <li><b>table / list</b> — answers in Markdown tables and bullet lists.</li>
              <li><b>related_term_distractor</b> — 代休 vs 振替休日, 海外出張 vs 国内出張.</li>
              <li><b>chunk_boundary</b> — rule/exception split across lines; table rows away from their header.</li>
              <li><b>unanswerable</b> — 7 questions the corpus cannot answer.</li>
            </ul>
            <p className="mt-3 text-xs text-muted">Not yet covered: kanji numerals (三日 vs 3日), vertical text, scanned PDFs/OCR noise, very long documents (&gt;20k chars), honorific/keigo paraphrase at scale, token-count comparisons (needs a real tokenizer/provider).</p>
          </Card>
          <Card title="Known limitations">
            <ul className="list-disc space-y-1 pl-5 text-sm text-ink-2">
              <li>Small synthetic corpus (5 documents, 41 questions): results are illustrative, not general claims about Japanese RAG.</li>
              <li>One author wrote documents, questions, annotations and the variant dictionary — this biases results toward configurations that use the dictionary.</li>
              <li>No held-out split; presets were fixed before the first run but any later tuning would overfit.</li>
              <li>The default embedder is a hashed character n-gram model, not a neural embedding; “hybrid” here combines two lexical signals unless a real embedding provider is configured.</li>
              <li>The demo generator is extractive and rule-based (labelled DEMO everywhere); it says nothing about LLM behaviour.</li>
              <li>The reranker is a query-coverage heuristic, not a cross-encoder.</li>
              <li>No significance testing; differences of one or two questions are noise.</li>
            </ul>
          </Card>
        </div>
      </div>
    </>
  );
}
