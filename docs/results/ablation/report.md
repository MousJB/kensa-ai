# Kensa AI benchmark report — run `d368c24d813b`

Generated from stored results of run `d368c24d813b` (created 2026-10-28T14:54:57.387698+00:00, fingerprint `fa320af7cfc84e1d`). Every number below is computed from that run; nothing is estimated.

> **Demo mode.** Pipelines `improved`, `improved-no-ja-norm`, `improved-no-rerank`, `improved-no-abstain` used the deterministic *extractive demo generator* (rule-based sentence selection, **not an LLM**). Retrieval, metrics and error analysis are real code paths; answer-quality numbers describe the extractive generator only.

## 1. Dataset

- **Kensa demo corpus (synthetic Japanese business documents)** (`demo-ja-v1` v1.0.0, content hash `4fd85199780e86e9`)
- Synthetic: **yes** · License: MIT (authored for this project; all organizations, products and addresses are fictional)
- Documents: 5 · Questions evaluated: 41

## 2. Configurations

### `improved` — B · Hybrid + rerank + abstention

Structure-aware chunks (headings, tables, lists; max 300 chars), Japanese normalization (NFKC, long-vowel folding, era→Western year), variant-dictionary query expansion, hybrid retrieval (BM25 over Janome words + char n-gram vectors, RRF fusion), query-coverage reranking with context selection, structured answer citing only the source chunk, abstention when evidence coverage < 0.5.

- Chunking: structure, size 300, overlap 0
- Normalization: NFKC=True, long-vowel fold=True, era→Western=True, kana fold=False; query expansion=True
- Retrieval: hybrid (tokenizer janome), top_k=3, candidates=10, RRF k=60
- Rerank: query-coverage heuristic, context selection ≥ 0.5× best
- Generation: extractive-demo, abstention=on (threshold 0.5), citations=source_chunk

### `improved-no-ja-norm` — B without Japanese normalization/expansion

Pipeline B without long-vowel folding, era conversion and query expansion.

- Chunking: structure, size 300, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: hybrid (tokenizer janome), top_k=3, candidates=10, RRF k=60
- Rerank: query-coverage heuristic, context selection ≥ 0.5× best
- Generation: extractive-demo, abstention=on (threshold 0.5), citations=source_chunk

### `improved-no-rerank` — B without rerank

Pipeline B with the reranker and context selection disabled.

- Chunking: structure, size 300, overlap 0
- Normalization: NFKC=True, long-vowel fold=True, era→Western=True, kana fold=False; query expansion=True
- Retrieval: hybrid (tokenizer janome), top_k=3, candidates=10, RRF k=60
- Rerank: off
- Generation: extractive-demo, abstention=on (threshold 0.5), citations=source_chunk

### `improved-no-abstain` — B without abstention

Pipeline B that always answers (isolates the abstention trade-off).

- Chunking: structure, size 300, overlap 0
- Normalization: NFKC=True, long-vowel fold=True, era→Western=True, kana fold=False; query expansion=True
- Retrieval: hybrid (tokenizer janome), top_k=3, candidates=10, RRF k=60
- Rerank: query-coverage heuristic, context selection ≥ 0.5× best
- Generation: extractive-demo, abstention=off, citations=source_chunk

Embedder: `local-hashing-char-ngram-tfidf` · Vector store: `memory` · Kensa version: `0.1.0`

## 3. Methodology

- Relevance: a retrieved chunk is relevant if it covers ≥ 50% of an annotated evidence span (character offsets).
- Recall@k = share of evidence spans covered by the top-k chunks; MRR = 1/rank of the first relevant chunk; nDCG@5 with binary relevance. Computed on answerable questions only.
- Answer correct = every annotated key fact appears in the normalized answer (answerable) or the system abstained (unanswerable). Character F1 is reported as a secondary, softer signal.
- Faithfulness = share of answer claims whose character bigrams are ≥ 80% contained in one context chunk (lexical, not entailment).
- Citation precision = share of cited chunks that cover evidence; citation hit = at least one does.
- All metrics are deterministic code; **no LLM-as-judge** was used.

## 4. Results

| Metric | `improved` | `improved-no-ja-norm` | `improved-no-rerank` | `improved-no-abstain` |
|---|---|---|---|---|
| Recall@1 | 94.1% | 94.1% | 82.4% | 94.1% |
| Recall@3 | 100.0% | 100.0% | 97.1% | 100.0% |
| Recall@5 | 100.0% | 100.0% | 100.0% | 100.0% |
| MRR | 0.966 | 0.966 | 0.900 | 0.966 |
| nDCG@5 | 0.963 | 0.963 | 0.914 | 0.963 |
| Answer accuracy (answerable) | 67.6% | 50.0% | 58.8% | 73.5% |
| Overall accuracy (incl. abstention) | 63.4% | 46.3% | 56.1% | 61.0% |
| Key-fact recall | 67.6% | 50.0% | 58.8% | 73.5% |
| Char F1 | 0.482 | 0.365 | 0.440 | 0.554 |
| Faithfulness (lexical) | 100.0% | 100.0% | 100.0% | 100.0% |
| Citation precision | 96.4% | 95.5% | 88.9% | 97.1% |
| Citation hit rate | 96.4% | 95.5% | 88.9% | 97.1% |
| Abstention accuracy (unanswerable) | 42.9% | 28.6% | 42.9% | 0.0% |
| False abstention rate (answerable) | 17.6% | 35.3% | 20.6% | 0.0% |

Questions: 41 (34 answerable, 7 unanswerable).

Per-question outcome, `improved` vs `improved-no-ja-norm`: both correct 19, only `improved` 7, only `improved-no-ja-norm` 0, both wrong 15.

### Accuracy by question category

| Category | n | `improved` acc. | `improved-no-ja-norm` acc. | `improved-no-rerank` acc. | `improved-no-abstain` acc. | `improved` R@3 | `improved-no-ja-norm` R@3 | `improved-no-rerank` R@3 | `improved-no-abstain` R@3 |
|---|---|---|---|---|---|---|---|---|---|
| chunk_boundary | 2 | 50.0% | 50.0% | 50.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| date_era | 4 | 75.0% | 50.0% | 75.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| direct | 7 | 71.4% | 71.4% | 57.1% | 71.4% | 100.0% | 100.0% | 100.0% | 100.0% |
| list | 2 | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| orthographic_variant | 5 | 100.0% | 80.0% | 80.0% | 100.0% | 100.0% | 100.0% | 80.0% | 100.0% |
| paraphrase | 7 | 71.4% | 57.1% | 71.4% | 71.4% | 100.0% | 100.0% | 100.0% | 100.0% |
| related_term_distractor | 7 | 57.1% | 28.6% | 42.9% | 42.9% | 100.0% | 100.0% | 100.0% | 100.0% |
| table | 5 | 80.0% | 80.0% | 40.0% | 80.0% | 100.0% | 100.0% | 80.0% | 100.0% |
| terminology_variant | 8 | 62.5% | 12.5% | 62.5% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% |
| unanswerable | 7 | 42.9% | 28.6% | 42.9% | 0.0% | N/A | N/A | N/A | N/A |

Category descriptions: `direct` — Simple lookup (control group); `orthographic_variant` — Kanji / kana / long-vowel / full-width / okurigana variants (表記ゆれ); `terminology_variant` — Synonyms, abbreviations and business terminology variants; `paraphrase` — Question wording differs from the document wording; `date_era` — Japanese era (和暦) vs. Western dates; `table` — Answer is in a table row; `list` — Answer is in a bulleted list; `chunk_boundary` — Answer depends on context that may be split across chunks; `related_term_distractor` — A related term appears in a different, wrong passage; `unanswerable` — The corpus does not contain the answer; the system should abstain.

## 5. Error breakdown

| Error category (all findings) | `improved` | `improved-no-ja-norm` | `improved-no-rerank` | `improved-no-abstain` |
|---|---|---|---|---|
| failure_to_abstain | 4 | 5 | 4 | 7 |
| unnecessary_abstention | 6 | 12 | 7 | 0 |
| irrelevant_context | 1 | 1 | 3 | 1 |
| answer_mismatch | 4 | 4 | 4 | 8 |
| incorrect_citation | 1 | 1 | 3 | 1 |
| evaluation_limitation | 0 | 0 | 1 | 0 |

A question can have several findings. Categories are assigned by deterministic rules from recorded data; the *hypotheses* attached to each finding in the UI/JSON are diagnostic guesses, not verified causes.

### Questions where `improved` and `improved-no-ja-norm` disagree

| Question | `improved` | `improved-no-ja-norm` |
|---|---|---|
| q004 かみづまりが起きたときの対処方法を教えてください。 | ✔ | ✘ unnecessary_abstention |
| q007 暗証番号は何文字以上にする必要がありますか？ | ✔ | ✘ unnecessary_abstention |
| q009 会社のノートパソコンをなくしてしまいました。いつまでにどこへ報告すればよいですか？ | ✔ | ✘ unnecessary_abstention |
| q017 事前に休日を振り替えた場合、休日出勤の割増賃金は出ますか？ | ✔ | ✘ unnecessary_abstention |
| q018 リモートワークは週に何日までできますか？ | ✔ | ✘ unnecessary_abstention |
| q019 テレワーク手当はいくらもらえますか？ | ✔ | ✘ unnecessary_abstention |
| u007 令和8年の夏季休暇は何日ですか？ | ✔ | ✘ failure_to_abstain |

## 6. Latency and cost

| Pipeline | index build | mean | p50 | p95 | max | tokens in/out | cost / query |
|---|---|---|---|---|---|---|---|
| `improved` | 361.7 ms | 3.6 ms | 3.4 ms | 4.9 ms | 6.4 ms | N/A | N/A |
| `improved-no-ja-norm` | 169.8 ms | 3.5 ms | 3.4 ms | 6.3 ms | 7.1 ms | N/A | N/A |
| `improved-no-rerank` | 177.4 ms | 4.3 ms | 3.7 ms | 7.2 ms | 7.8 ms | N/A | N/A |
| `improved-no-abstain` | 307.1 ms | 3.8 ms | 3.7 ms | 6.1 ms | 8.4 ms | N/A | N/A |

Latency is wall-clock time measured in-process on the machine that ran the evaluation (single run, no warm-up repetitions beyond loading the tokenizer dictionary). p50 needs ≥ 5 samples and p95 ≥ 20, otherwise N/A. Token usage and cost are N/A unless a real provider reported usage and prices were configured.

## 7. Limitations

- The corpus is small and synthetic; results do not generalise to real document collections.
- The same author wrote the documents, questions, annotations and the variant dictionary used for query expansion; this favours configurations that use the dictionary.
- Pipeline settings were fixed before running, but there is no held-out split; any later tuning on these questions would overfit.
- The local embedder is a hashed character n-gram model, not a semantic embedding model.
- Answers come from an extractive demo generator; faithfulness is high by construction and answer-quality numbers say nothing about LLM behaviour.
- Key-fact matching can accept a fact taken from the wrong line (e.g. a short number) and reject a correct paraphrase; see `evaluation_limitation` findings.

## 8. Observations

- Highest Recall@3: `improved` (100.0%); lowest: `improved-no-rerank` (97.1%).
- Highest answer accuracy: `improved-no-abstain` (73.5%); lowest: `improved-no-ja-norm` (50.0%).
- Highest abstention accuracy on unanswerable questions: `improved` (42.9%); lowest: `improved-no-abstain` (0.0%).
- Highest false abstention rate: `improved-no-ja-norm` (35.3%); lowest: `improved-no-abstain` (0.0%).
- Highest citation precision: `improved-no-abstain` (97.1%); lowest: `improved-no-rerank` (88.9%).
- Most frequent primary errors for `improved`: unnecessary_abstention (6), answer_mismatch (4).
- Most frequent primary errors for `improved-no-ja-norm`: unnecessary_abstention (12), failure_to_abstain (5).
- Most frequent primary errors for `improved-no-rerank`: unnecessary_abstention (7), answer_mismatch (4).
- Most frequent primary errors for `improved-no-abstain`: answer_mismatch (8), failure_to_abstain (7).
- These observations hold for this dataset and these settings only. A higher score here is evidence, not proof, that a configuration is better; confirm on a larger, independently annotated set.
