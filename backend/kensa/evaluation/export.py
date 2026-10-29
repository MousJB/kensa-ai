"""Exports (JSON, CSV) and the Markdown benchmark report — generated only from stored data."""

from __future__ import annotations

import csv
import io
from typing import Any

from kensa.data.schema import KNOWN_CATEGORIES
from kensa.evaluation.classify import ERROR_CATEGORIES

CSV_COLUMNS = [
    "run_id", "pipeline_id", "question_id", "question", "categories", "answerable", "answer",
    "reference_answer", "abstained", "answer_correct", "key_fact_recall", "exact_match", "char_f1",
    "recall_at_1", "recall_at_3", "recall_at_5", "mrr", "ndcg_at_5", "gold_rank", "faithfulness",
    "citation_precision", "citation_hit", "citations", "primary_error", "error_categories",
    "evidence_score", "provider", "model", "is_mock", "retrieval_ms", "rerank_ms", "generation_ms",
    "total_ms", "input_tokens", "output_tokens", "cost_usd", "provider_error",
]


def _csv_safe(v: Any) -> Any:
    # Neutralise spreadsheet formula injection for text cells.
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def results_to_csv(results: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    w.writeheader()
    for r in results:
        sc = r["scores"]
        row = {
            **{k: r.get(k) for k in CSV_COLUMNS if k in r},
            **{k: sc.get(k) for k in CSV_COLUMNS if k in sc},
            "categories": "|".join(r["categories"]),
            "citations": "|".join(r["citations"]),
            "error_categories": "|".join(e["category"] for e in r["errors"]),
        }
        w.writerow({k: _csv_safe(row.get(k)) for k in CSV_COLUMNS})
    return buf.getvalue()


def _f(v: Any, pct: bool = False) -> str:
    if v is None:
        return "N/A"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v * 100:.1f}%" if pct else f"{v:.3f}"
    return str(v)


def _ms(v: Any) -> str:
    return "N/A" if v is None else f"{v:.1f} ms"


def build_report(run: dict[str, Any], results: list[dict[str, Any]], dataset: dict[str, Any]) -> str:
    """Markdown benchmark report built strictly from a completed run's stored data."""
    if run["status"] != "completed" or not run.get("summary"):
        raise ValueError("A report can only be generated for a completed run.")
    S = run["summary"]["pipelines"]
    pids = list(S)
    L: list[str] = []
    a = L.append
    a(f"# Kensa AI benchmark report — run `{run['id']}`")
    a("")
    a(f"Generated from stored results of run `{run['id']}` (created {run['created_at']}, fingerprint "
      f"`{run['fingerprint']}`). Every number below is computed from that run; nothing is estimated.")
    a("")
    mock = [p for p in pids if S[p]["is_mock"]]
    if mock:
        a("> **Demo mode.** Pipelines " + ", ".join(f"`{p}`" for p in mock) + " used the deterministic "
          "*extractive demo generator* (rule-based sentence selection, **not an LLM**). Retrieval, metrics and "
          "error analysis are real code paths; answer-quality numbers describe the extractive generator only.")
        a("")
    real = [p for p in pids if not S[p]["is_mock"]]
    if real:
        a("> **Real LLM.** Pipelines " + ", ".join(f"`{p}` ({S[p]['provider']}: `{S[p]['model']}`)" for p in real)
          + " called an external LLM. Their answers, token counts and costs are as reported by the provider"
          + (" (" + ", ".join(f"`{p}`: {S[p]['provider_errors']} failed calls" for p in real if S[p]["provider_errors"]) + ")"
             if any(S[p]["provider_errors"] for p in real) else "") + ".")
        a("")
    a("## 1. Dataset")
    a("")
    a(f"- **{dataset['name']}** (`{dataset['id']}` v{dataset['version']}, content hash `{run['dataset_hash']}`)")
    a(f"- Synthetic: **{'yes' if dataset['synthetic'] else 'no'}** · License: {dataset['license']}")
    a(f"- Documents: {len(dataset['documents'])} · Questions evaluated: {len(run['settings']['question_ids'])}")
    a("")
    a("## 2. Configurations")
    a("")
    for p in run["pipelines"]:
        r = p["retrieval"]
        a(f"### `{p['id']}` — {p['name']}")
        a("")
        a(p["description"])
        a("")
        a(f"- Chunking: {p['chunking']['strategy']}, size {p['chunking']['chunk_size']}, overlap {p['chunking']['overlap']}")
        n = p["normalization"]
        a(f"- Normalization: NFKC={n['nfkc']}, long-vowel fold={n['fold_long_vowel']}, era→Western={n['era_to_western']}, "
          f"kana fold={n['kana_fold']}; query expansion={p['query_expansion']}")
        a(f"- Retrieval: {r['mode']} (tokenizer {r['tokenizer']}), top_k={r['top_k']}, candidates={r['candidate_k']}"
          + (f", RRF k={r['rrf_k']}" if r["mode"] == "hybrid" else ""))
        a(f"- Rerank: {'query-coverage heuristic' if p['rerank']['enabled'] else 'off'}"
          + (f", context selection ≥ {p['rerank']['min_relative_score']}× best" if p["rerank"]["enabled"] else ""))
        g = p["generation"]
        a(f"- Generation: {run['settings']['generators'].get(p['id'])}, abstention={('on (instructed in prompt)' if g['provider'] == 'llm' else 'on (threshold ' + str(g['min_evidence_score']) + ')') if g['abstain'] else 'off'}, citations={g['citation_mode']}")
        a("")
    a(f"Embedder: `{run['settings']['embedder']}` · Vector store: `{run['settings']['vector_store']}` · "
      f"Kensa version: `{run['settings']['kensa_version']}`")
    a("")
    a("## 3. Methodology")
    a("")
    a("- Relevance: a retrieved chunk is relevant if it covers ≥ "
      f"{int(run['settings']['relevance_min_overlap'] * 100)}% of an annotated evidence span (character offsets).")
    a("- Recall@k = share of evidence spans covered by the top-k chunks; MRR = 1/rank of the first relevant chunk; "
      "nDCG@5 with binary relevance. Computed on answerable questions only.")
    a("- Answer correct = every annotated key fact appears in the normalized answer (answerable) or the system "
      "abstained (unanswerable). Character F1 is reported as a secondary, softer signal.")
    a(f"- Faithfulness = share of answer claims whose character bigrams are ≥ {int(run['settings']['support_threshold'] * 100)}% "
      "contained in one context chunk (lexical, not entailment).")
    a("- Citation precision = share of cited chunks that cover evidence; citation hit = at least one does.")
    a("- All metrics are deterministic code; **no LLM-as-judge** was used.")
    a("")
    a("## 4. Results")
    a("")
    rows = [
        ("Recall@1", "recall_at_1", True), ("Recall@3", "recall_at_3", True), ("Recall@5", "recall_at_5", True),
        ("MRR", "mrr", False), ("nDCG@5", "ndcg_at_5", False),
        ("Answer accuracy (answerable)", "answer_accuracy", True),
        ("Overall accuracy (incl. abstention)", "overall_accuracy", True),
        ("Key-fact recall", "key_fact_recall", True), ("Char F1", "char_f1", False),
        ("Faithfulness (lexical)", "faithfulness", True), ("Citation precision", "citation_precision", True),
        ("Citation hit rate", "citation_hit_rate", True),
        ("Abstention accuracy (unanswerable)", "abstention_accuracy", True),
        ("False abstention rate (answerable)", "false_abstention_rate", True),
    ]
    a("| Metric | " + " | ".join(f"`{p}`" for p in pids) + " |")
    a("|---|" + "---|" * len(pids))
    for label, key, pct in rows:
        a(f"| {label} | " + " | ".join(_f(S[p][key], pct) for p in pids) + " |")
    a("")
    a(f"Questions: {S[pids[0]]['n_questions']} ({S[pids[0]]['n_answerable']} answerable, {S[pids[0]]['n_unanswerable']} unanswerable).")
    a("")
    if "pairwise" in run["summary"]:
        pw = run["summary"]["pairwise"]
        a(f"Per-question outcome, `{pw['a']}` vs `{pw['b']}`: both correct {pw['both_correct']}, only `{pw['a']}` "
          f"{pw['only_' + pw['a']]}, only `{pw['b']}` {pw['only_' + pw['b']]}, both wrong {pw['both_wrong']}.")
        a("")
    a("### Accuracy by question category")
    a("")
    cats = sorted({c for p in pids for c in S[p]["by_category"]})
    a("| Category | n | " + " | ".join(f"`{p}` acc." for p in pids) + " | " + " | ".join(f"`{p}` R@3" for p in pids) + " |")
    a("|---|---|" + "---|" * (2 * len(pids)))
    for c in cats:
        n = S[pids[0]]["by_category"].get(c, {}).get("n_questions", 0)
        accs = [_f(S[p]["by_category"].get(c, {}).get("overall_accuracy"), True) for p in pids]
        r3 = [_f(S[p]["by_category"].get(c, {}).get("recall_at_3"), True) for p in pids]
        a(f"| {c} | {n} | " + " | ".join(accs) + " | " + " | ".join(r3) + " |")
    a("")
    a("Category descriptions: " + "; ".join(f"`{k}` — {v}" for k, v in KNOWN_CATEGORIES.items() if k in cats) + ".")
    a("")
    a("## 5. Error breakdown")
    a("")
    allcats = [c for c in ERROR_CATEGORIES if any(c in S[p]["error_counts"] for p in pids)]
    a("| Error category (all findings) | " + " | ".join(f"`{p}`" for p in pids) + " |")
    a("|---|" + "---|" * len(pids))
    for c in allcats:
        a(f"| {c} | " + " | ".join(str(S[p]["error_counts"].get(c, 0)) for p in pids) + " |")
    a("")
    a("A question can have several findings. Categories are assigned by deterministic rules from recorded data; "
      "the *hypotheses* attached to each finding in the UI/JSON are diagnostic guesses, not verified causes.")
    a("")
    by_q: dict[str, dict[str, dict[str, Any]]] = {}
    for r in results:
        by_q.setdefault(r["question_id"], {})[r["pipeline_id"]] = r
    if len(pids) >= 2:
        a(f"### Questions where `{pids[0]}` and `{pids[1]}` disagree")
        a("")
        a(f"| Question | `{pids[0]}` | `{pids[1]}` |")
        a("|---|---|---|")
        for qid, d in by_q.items():
            x, y = d.get(pids[0]), d.get(pids[1])
            if x and y and x["scores"]["answer_correct"] != y["scores"]["answer_correct"]:
                fmt = lambda r: "✔" if r["scores"]["answer_correct"] else f"✘ {r['primary_error'] or ''}"  # noqa: E731
                a(f"| {qid} {x['question']} | {fmt(x)} | {fmt(y)} |")
        a("")
    a("## 6. Latency and cost")
    a("")
    a("| Pipeline | index build | mean | p50 | p95 | max | tokens in/out | cost / query | total cost |")
    a("|---|---|---|---|---|---|---|---|---|")
    for p in pids:
        lat = S[p]["latency"]
        tok = "N/A" if S[p]["input_tokens"] is None else f"{S[p]['input_tokens']}/{S[p]['output_tokens']}"
        cost = "N/A" if S[p]["cost_per_query_usd"] is None else f"${S[p]['cost_per_query_usd']:.6f}"
        total = "N/A" if S[p].get("total_cost_usd") is None else f"${S[p]['total_cost_usd']:.6f}"
        a(f"| `{p}` | {_ms(S[p]['index_ms'])} | {_ms(lat['mean_ms'])} | {_ms(lat['p50_ms'])} | {_ms(lat['p95_ms'])} | {_ms(lat['max_ms'])} | {tok} | {cost} | {total} |")
    a("")
    a("Latency is wall-clock time measured in-process on the machine that ran the evaluation (single run, no warm-up "
      "repetitions beyond loading the tokenizer dictionary). p50 needs ≥ 5 samples and p95 ≥ 20, otherwise N/A. "
      "Token usage and cost are N/A unless a real provider reported them (OpenRouter returns the billed cost per "
      "request) or prices were configured. LLM latency includes the network round trip to the provider.")
    a("")
    a("## 7. Limitations")
    a("")
    a("- The corpus is small and synthetic; results do not generalise to real document collections.")
    a("- The same author wrote the documents, questions, annotations and the variant dictionary used for query "
      "expansion; this favours configurations that use the dictionary.")
    a("- Pipeline settings were fixed before running, but there is no held-out split; any later tuning on these "
      "questions would overfit.")
    a("- The local embedder is a hashed character n-gram model, not a semantic embedding model.")
    if mock:
        a("- Answers come from an extractive demo generator; faithfulness is high by construction and answer-quality "
          "numbers say nothing about LLM behaviour.")
    a("- Key-fact matching can accept a fact taken from the wrong line (e.g. a short number) and reject a correct "
      "paraphrase; see `evaluation_limitation` findings.")
    a("")
    a("## 8. Observations")
    a("")
    a(_observations(S, pids))
    a("")
    return "\n".join(L)


def _observations(S: dict[str, Any], pids: list[str]) -> str:
    """Comparative statements derived mechanically from the summary (no free-form claims)."""
    out = []
    keys = [("recall_at_3", "Recall@3"), ("answer_accuracy", "answer accuracy"),
            ("abstention_accuracy", "abstention accuracy on unanswerable questions"),
            ("false_abstention_rate", "false abstention rate"), ("citation_precision", "citation precision")]
    for k, label in keys:
        vals = {p: S[p][k] for p in pids if S[p][k] is not None}
        if len(vals) < 2:
            continue
        best = max(vals, key=lambda p: vals[p])
        worst = min(vals, key=lambda p: vals[p])
        if vals[best] == vals[worst]:
            out.append(f"- {label.capitalize()} is identical across pipelines ({vals[best] * 100:.1f}%).")
        else:
            out.append(f"- Highest {label}: `{best}` ({vals[best] * 100:.1f}%); lowest: `{worst}` ({vals[worst] * 100:.1f}%).")
    for p in pids:
        top = sorted(((c, n) for c, n in S[p]["primary_error_counts"].items() if c != "none"), key=lambda x: -x[1])[:2]
        if top:
            out.append(f"- Most frequent primary errors for `{p}`: " + ", ".join(f"{c} ({n})" for c, n in top) + ".")
    out.append("- These observations hold for this dataset and these settings only. A higher score here is evidence, "
               "not proof, that a configuration is better; confirm on a larger, independently annotated set.")
    return "\n".join(out)
