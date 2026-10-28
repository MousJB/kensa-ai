# Kensa AI benchmark report — run `d0b42dd66dac`

Generated from stored results of run `d0b42dd66dac` (created 2026-10-28T14:54:54.775012+00:00, fingerprint `b523962f406d5464`). Every number below is computed from that run; nothing is estimated.

> **Demo mode.** Pipelines `baseline`, `improved` used the deterministic *extractive demo generator* (rule-based sentence selection, **not an LLM**). Retrieval, metrics and error analysis are real code paths; answer-quality numbers describe the extractive generator only.

## 1. Dataset

- **Kensa demo corpus (synthetic Japanese business documents)** (`demo-ja-v1` v1.0.0, content hash `4fd85199780e86e9`)
- Synthetic: **yes** · License: MIT (authored for this project; all organizations, products and addresses are fictional)
- Documents: 5 · Questions evaluated: 41

## 2. Configurations

### `baseline` — A · Baseline BM25

Fixed 200-char chunks without overlap, minimal normalization (NFKC, lowercase), BM25 over character bigrams, top-3 context, extractive answer, always answers, cites every retrieved context chunk.

- Chunking: fixed, size 200, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: bm25 (tokenizer char_bigram), top_k=3, candidates=10
- Rerank: off
- Generation: extractive-demo, abstention=off, citations=all_context

### `improved` — B · Hybrid + rerank + abstention

Structure-aware chunks (headings, tables, lists; max 300 chars), Japanese normalization (NFKC, long-vowel folding, era→Western year), variant-dictionary query expansion, hybrid retrieval (BM25 over Janome words + char n-gram vectors, RRF fusion), query-coverage reranking with context selection, structured answer citing only the source chunk, abstention when evidence coverage < 0.5.

- Chunking: structure, size 300, overlap 0
- Normalization: NFKC=True, long-vowel fold=True, era→Western=True, kana fold=False; query expansion=True
- Retrieval: hybrid (tokenizer janome), top_k=3, candidates=10, RRF k=60
- Rerank: query-coverage heuristic, context selection ≥ 0.5× best
- Generation: extractive-demo, abstention=on (threshold 0.5), citations=source_chunk

Embedder: `local-hashing-char-ngram-tfidf` · Vector store: `memory` · Kensa version: `0.1.0`

## 3. Methodology

- Relevance: a retrieved chunk is relevant if it covers ≥ 50% of an annotated evidence span (character offsets).
- Recall@k = share of evidence spans covered by the top-k chunks; MRR = 1/rank of the first relevant chunk; nDCG@5 with binary relevance. Computed on answerable questions only.
- Answer correct = every annotated key fact appears in the normalized answer (answerable) or the system abstained (unanswerable). Character F1 is reported as a secondary, softer signal.
- Faithfulness = share of answer claims whose character bigrams are ≥ 80% contained in one context chunk (lexical, not entailment).
- Citation precision = share of cited chunks that cover evidence; citation hit = at least one does.
- All metrics are deterministic code; **no LLM-as-judge** was used.

## 4. Results

| Metric | `baseline` | `improved` |
|---|---|---|
| Recall@1 | 70.6% | 94.1% |
| Recall@3 | 88.2% | 100.0% |
| Recall@5 | 97.1% | 100.0% |
| MRR | 0.802 | 0.966 |
| nDCG@5 | 0.832 | 0.963 |
| Answer accuracy (answerable) | 50.0% | 67.6% |
| Overall accuracy (incl. abstention) | 41.5% | 63.4% |
| Key-fact recall | 50.0% | 67.6% |
| Char F1 | 0.451 | 0.482 |
| Faithfulness (lexical) | 100.0% | 100.0% |
| Citation precision | 29.4% | 96.4% |
| Citation hit rate | 88.2% | 96.4% |
| Abstention accuracy (unanswerable) | 0.0% | 42.9% |
| False abstention rate (answerable) | 0.0% | 17.6% |

Questions: 41 (34 answerable, 7 unanswerable).

Per-question outcome, `baseline` vs `improved`: both correct 16, only `baseline` 1, only `improved` 10, both wrong 14.

### Accuracy by question category

| Category | n | `baseline` acc. | `improved` acc. | `baseline` R@3 | `improved` R@3 |
|---|---|---|---|---|---|
| chunk_boundary | 2 | 50.0% | 50.0% | 100.0% | 100.0% |
| date_era | 4 | 50.0% | 75.0% | 100.0% | 100.0% |
| direct | 7 | 42.9% | 71.4% | 100.0% | 100.0% |
| list | 2 | 0.0% | 0.0% | 100.0% | 100.0% |
| orthographic_variant | 5 | 60.0% | 100.0% | 80.0% | 100.0% |
| paraphrase | 7 | 71.4% | 71.4% | 100.0% | 100.0% |
| related_term_distractor | 7 | 14.3% | 57.1% | 100.0% | 100.0% |
| table | 5 | 40.0% | 80.0% | 80.0% | 100.0% |
| terminology_variant | 8 | 50.0% | 62.5% | 62.5% | 100.0% |
| unanswerable | 7 | 0.0% | 42.9% | N/A | N/A |

Category descriptions: `direct` — Simple lookup (control group); `orthographic_variant` — Kanji / kana / long-vowel / full-width / okurigana variants (表記ゆれ); `terminology_variant` — Synonyms, abbreviations and business terminology variants; `paraphrase` — Question wording differs from the document wording; `date_era` — Japanese era (和暦) vs. Western dates; `table` — Answer is in a table row; `list` — Answer is in a bulleted list; `chunk_boundary` — Answer depends on context that may be split across chunks; `related_term_distractor` — A related term appears in a different, wrong passage; `unanswerable` — The corpus does not contain the answer; the system should abstain.

## 5. Error breakdown

| Error category (all findings) | `baseline` | `improved` |
|---|---|---|
| failure_to_abstain | 7 | 4 |
| unnecessary_abstention | 0 | 6 |
| retrieval_miss | 1 | 0 |
| poor_ranking | 3 | 0 |
| irrelevant_context | 5 | 1 |
| answer_mismatch | 8 | 4 |
| incorrect_citation | 4 | 1 |
| evaluation_limitation | 1 | 0 |

A question can have several findings. Categories are assigned by deterministic rules from recorded data; the *hypotheses* attached to each finding in the UI/JSON are diagnostic guesses, not verified causes.

### Questions where `baseline` and `improved` disagree

| Question | `baseline` | `improved` |
|---|---|---|
| q001 KS-200の印刷速度はどれくらいですか？ | ✘ answer_mismatch | ✔ |
| q003 プリンタにE05と表示されたらどうすればよいですか？ | ✘ poor_ranking | ✔ |
| q004 かみづまりが起きたときの対処方法を教えてください。 | ✘ irrelevant_context | ✔ |
| q006 二段階認証にSMSを使ってもいいですか？ | ✔ | ✘ unnecessary_abstention |
| q010 USBメモリを業務で使ってもよいですか？ | ✘ answer_mismatch | ✔ |
| q017 事前に休日を振り替えた場合、休日出勤の割増賃金は出ますか？ | ✘ irrelevant_context | ✔ |
| q018 リモートワークは週に何日までできますか？ | ✘ poor_ranking | ✔ |
| q019 テレワーク手当はいくらもらえますか？ | ✘ poor_ranking | ✔ |
| u005 会社が推奨するパスワード管理ソフトは何ですか？ | ✘ failure_to_abstain | ✔ |
| u006 KS-200の定期点検の費用はいくらですか？ | ✘ failure_to_abstain | ✔ |
| u007 令和8年の夏季休暇は何日ですか？ | ✘ failure_to_abstain | ✔ |

## 6. Latency and cost

| Pipeline | index build | mean | p50 | p95 | max | tokens in/out | cost / query |
|---|---|---|---|---|---|---|---|
| `baseline` | 3.3 ms | 3.9 ms | 3.0 ms | 5.9 ms | 31.0 ms | N/A | N/A |
| `improved` | 466.3 ms | 6.7 ms | 6.3 ms | 8.8 ms | 13.6 ms | N/A | N/A |

Latency is wall-clock time measured in-process on the machine that ran the evaluation (single run, no warm-up repetitions beyond loading the tokenizer dictionary). p50 needs ≥ 5 samples and p95 ≥ 20, otherwise N/A. Token usage and cost are N/A unless a real provider reported usage and prices were configured.

## 7. Limitations

- The corpus is small and synthetic; results do not generalise to real document collections.
- The same author wrote the documents, questions, annotations and the variant dictionary used for query expansion; this favours configurations that use the dictionary.
- Pipeline settings were fixed before running, but there is no held-out split; any later tuning on these questions would overfit.
- The local embedder is a hashed character n-gram model, not a semantic embedding model.
- Answers come from an extractive demo generator; faithfulness is high by construction and answer-quality numbers say nothing about LLM behaviour.
- Key-fact matching can accept a fact taken from the wrong line (e.g. a short number) and reject a correct paraphrase; see `evaluation_limitation` findings.

## 8. Observations

- Highest Recall@3: `improved` (100.0%); lowest: `baseline` (88.2%).
- Highest answer accuracy: `improved` (67.6%); lowest: `baseline` (50.0%).
- Highest abstention accuracy on unanswerable questions: `improved` (42.9%); lowest: `baseline` (0.0%).
- Highest false abstention rate: `improved` (17.6%); lowest: `baseline` (0.0%).
- Highest citation precision: `improved` (96.4%); lowest: `baseline` (29.4%).
- Most frequent primary errors for `baseline`: answer_mismatch (8), failure_to_abstain (7).
- Most frequent primary errors for `improved`: unnecessary_abstention (6), answer_mismatch (4).
- These observations hold for this dataset and these settings only. A higher score here is evidence, not proof, that a configuration is better; confirm on a larger, independently annotated set.
