# Kensa AI benchmark report — run `188a8bb02c51`

Generated from stored results of run `188a8bb02c51` (created 2026-10-28T14:55:01.011008+00:00, fingerprint `2214a585571e90ed`). Every number below is computed from that run; nothing is estimated.

> **Demo mode.** Pipelines `bm25-janome`, `bm25-whitespace`, `vector-only`, `baseline` used the deterministic *extractive demo generator* (rule-based sentence selection, **not an LLM**). Retrieval, metrics and error analysis are real code paths; answer-quality numbers describe the extractive generator only.

## 1. Dataset

- **Kensa demo corpus (synthetic Japanese business documents)** (`demo-ja-v1` v1.0.0, content hash `4fd85199780e86e9`)
- Synthetic: **yes** · License: MIT (authored for this project; all organizations, products and addresses are fictional)
- Documents: 5 · Questions evaluated: 41

## 2. Configurations

### `bm25-janome` — BM25 · Janome words

Baseline with Janome word tokens instead of char bigrams.

- Chunking: fixed, size 200, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: bm25 (tokenizer janome), top_k=3, candidates=10
- Rerank: off
- Generation: extractive-demo, abstention=off, citations=all_context

### `bm25-whitespace` — BM25 · whitespace (negative control)

Baseline with whitespace tokenization. Japanese has no spaces, so this is expected to fail; it shows why tokenization matters.

- Chunking: fixed, size 200, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: bm25 (tokenizer whitespace), top_k=3, candidates=10
- Rerank: off
- Generation: extractive-demo, abstention=off, citations=all_context

### `vector-only` — Vector only (local char n-gram embedder)

Baseline chunking with vector retrieval only. With the default local embedder this is NOT semantic search.

- Chunking: fixed, size 200, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: vector (tokenizer char_bigram), top_k=3, candidates=10
- Rerank: off
- Generation: extractive-demo, abstention=off, citations=all_context

### `baseline` — A · Baseline BM25

Fixed 200-char chunks without overlap, minimal normalization (NFKC, lowercase), BM25 over character bigrams, top-3 context, extractive answer, always answers, cites every retrieved context chunk.

- Chunking: fixed, size 200, overlap 0
- Normalization: NFKC=True, long-vowel fold=False, era→Western=False, kana fold=False; query expansion=False
- Retrieval: bm25 (tokenizer char_bigram), top_k=3, candidates=10
- Rerank: off
- Generation: extractive-demo, abstention=off, citations=all_context

Embedder: `local-hashing-char-ngram-tfidf` · Vector store: `memory` · Kensa version: `0.1.0`

## 3. Methodology

- Relevance: a retrieved chunk is relevant if it covers ≥ 50% of an annotated evidence span (character offsets).
- Recall@k = share of evidence spans covered by the top-k chunks; MRR = 1/rank of the first relevant chunk; nDCG@5 with binary relevance. Computed on answerable questions only.
- Answer correct = every annotated key fact appears in the normalized answer (answerable) or the system abstained (unanswerable). Character F1 is reported as a secondary, softer signal.
- Faithfulness = share of answer claims whose character bigrams are ≥ 80% contained in one context chunk (lexical, not entailment).
- Citation precision = share of cited chunks that cover evidence; citation hit = at least one does.
- All metrics are deterministic code; **no LLM-as-judge** was used.

## 4. Results

| Metric | `bm25-janome` | `bm25-whitespace` | `vector-only` | `baseline` |
|---|---|---|---|---|
| Recall@1 | 82.4% | 0.0% | 61.8% | 70.6% |
| Recall@3 | 94.1% | 0.0% | 79.4% | 88.2% |
| Recall@5 | 94.1% | 0.0% | 91.2% | 97.1% |
| MRR | 0.877 | 0.000 | 0.721 | 0.802 |
| nDCG@5 | 0.883 | 0.000 | 0.757 | 0.832 |
| Answer accuracy (answerable) | 58.8% | 0.0% | 44.1% | 50.0% |
| Overall accuracy (incl. abstention) | 48.8% | 17.1% | 36.6% | 41.5% |
| Key-fact recall | 58.8% | 0.0% | 44.1% | 50.0% |
| Char F1 | 0.506 | 0.000 | 0.411 | 0.451 |
| Faithfulness (lexical) | 100.0% | N/A | 100.0% | 100.0% |
| Citation precision | 35.8% | N/A | 26.5% | 29.4% |
| Citation hit rate | 94.1% | N/A | 79.4% | 88.2% |
| Abstention accuracy (unanswerable) | 0.0% | 100.0% | 0.0% | 0.0% |
| False abstention rate (answerable) | 0.0% | 100.0% | 0.0% | 0.0% |

Questions: 41 (34 answerable, 7 unanswerable).

Per-question outcome, `bm25-janome` vs `bm25-whitespace`: both correct 0, only `bm25-janome` 20, only `bm25-whitespace` 7, both wrong 14.

### Accuracy by question category

| Category | n | `bm25-janome` acc. | `bm25-whitespace` acc. | `vector-only` acc. | `baseline` acc. | `bm25-janome` R@3 | `bm25-whitespace` R@3 | `vector-only` R@3 | `baseline` R@3 |
|---|---|---|---|---|---|---|---|---|---|
| chunk_boundary | 2 | 50.0% | 0.0% | 50.0% | 50.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| date_era | 4 | 50.0% | 25.0% | 50.0% | 50.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| direct | 7 | 42.9% | 0.0% | 42.9% | 42.9% | 100.0% | 0.0% | 100.0% | 100.0% |
| list | 2 | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 100.0% | 100.0% |
| orthographic_variant | 5 | 80.0% | 0.0% | 60.0% | 60.0% | 80.0% | 0.0% | 60.0% | 80.0% |
| paraphrase | 7 | 71.4% | 0.0% | 57.1% | 71.4% | 100.0% | 0.0% | 85.7% | 100.0% |
| related_term_distractor | 7 | 14.3% | 42.9% | 14.3% | 14.3% | 75.0% | 0.0% | 75.0% | 100.0% |
| table | 5 | 60.0% | 0.0% | 40.0% | 40.0% | 100.0% | 0.0% | 80.0% | 80.0% |
| terminology_variant | 8 | 75.0% | 0.0% | 25.0% | 50.0% | 87.5% | 0.0% | 37.5% | 62.5% |
| unanswerable | 7 | 0.0% | 100.0% | 0.0% | 0.0% | N/A | N/A | N/A | N/A |

Category descriptions: `direct` — Simple lookup (control group); `orthographic_variant` — Kanji / kana / long-vowel / full-width / okurigana variants (表記ゆれ); `terminology_variant` — Synonyms, abbreviations and business terminology variants; `paraphrase` — Question wording differs from the document wording; `date_era` — Japanese era (和暦) vs. Western dates; `table` — Answer is in a table row; `list` — Answer is in a bulleted list; `chunk_boundary` — Answer depends on context that may be split across chunks; `related_term_distractor` — A related term appears in a different, wrong passage; `unanswerable` — The corpus does not contain the answer; the system should abstain.

## 5. Error breakdown

| Error category (all findings) | `bm25-janome` | `bm25-whitespace` | `vector-only` | `baseline` |
|---|---|---|---|---|
| failure_to_abstain | 7 | 0 | 7 | 7 |
| unnecessary_abstention | 0 | 34 | 0 | 0 |
| retrieval_miss | 2 | 0 | 3 | 1 |
| poor_ranking | 0 | 0 | 4 | 3 |
| irrelevant_context | 3 | 0 | 4 | 5 |
| answer_mismatch | 9 | 0 | 8 | 8 |
| incorrect_citation | 2 | 0 | 7 | 4 |
| evaluation_limitation | 1 | 0 | 1 | 1 |

A question can have several findings. Categories are assigned by deterministic rules from recorded data; the *hypotheses* attached to each finding in the UI/JSON are diagnostic guesses, not verified causes.

### Questions where `bm25-janome` and `bm25-whitespace` disagree

| Question | `bm25-janome` | `bm25-whitespace` |
|---|---|---|
| q003 プリンタにE05と表示されたらどうすればよいですか？ | ✔ | ✘ unnecessary_abstention |
| q005 社外からシステムにログインするときに必要な認証は何ですか？ | ✔ | ✘ unnecessary_abstention |
| q006 二段階認証にSMSを使ってもいいですか？ | ✔ | ✘ unnecessary_abstention |
| q007 暗証番号は何文字以上にする必要がありますか？ | ✔ | ✘ unnecessary_abstention |
| q009 会社のノートパソコンをなくしてしまいました。いつまでにどこへ報告すればよいですか？ | ✔ | ✘ unnecessary_abstention |
| q012 ChatGPTのような外部のAIに顧客データを入力してもいいですか？ | ✔ | ✘ unnecessary_abstention |
| q013 2025年11月17日から何が始まりますか？ | ✔ | ✘ unnecessary_abstention |
| q014 旧住所で郵便物を受け取れるのは2025年の何日までですか？ | ✔ | ✘ unnecessary_abstention |
| q016 休日出勤した後に代休を取った場合、割増賃金は支払われますか？ | ✔ | ✘ unnecessary_abstention |
| q018 リモートワークは週に何日までできますか？ | ✔ | ✘ unnecessary_abstention |
| q019 テレワーク手当はいくらもらえますか？ | ✔ | ✘ unnecessary_abstention |
| q021 入社して最初にもらえる有給休暇は何日ですか？ | ✔ | ✘ unnecessary_abstention |
| q025 展示会でホテルが上限額以内で取れない場合はどうなりますか？ | ✔ | ✘ unnecessary_abstention |
| q026 出張旅費の精算期限はいつですか？ | ✔ | ✘ unnecessary_abstention |
| q027 KS-200で使える最大の用紙サイズは？ | ✔ | ✘ unnecessary_abstention |
| q028 プリンタのスリープまでの時間を変更するにはどうすればいいですか？ | ✔ | ✘ unnecessary_abstention |
| q029 トナーは何枚くらい印刷できますか？ | ✔ | ✘ unnecessary_abstention |
| q030 Ｅ０７エラーの原因は何ですか？ | ✔ | ✘ unnecessary_abstention |
| q032 新本社に来客用の駐車場はありますか？ | ✔ | ✘ unnecessary_abstention |
| q033 引っ越し作業中、社内システムはいつからいつまで止まりますか？ | ✔ | ✘ unnecessary_abstention |
| u001 海外出張の日当はいくらですか？ | ✘ failure_to_abstain | ✔ |
| u002 KS-200のトナーカートリッジの価格はいくらですか？ | ✘ failure_to_abstain | ✔ |
| u003 新本社の最寄り駅はどこですか？ | ✘ failure_to_abstain | ✔ |
| u004 介護休業は何日まで取得できますか？ | ✘ failure_to_abstain | ✔ |
| u005 会社が推奨するパスワード管理ソフトは何ですか？ | ✘ failure_to_abstain | ✔ |
| u006 KS-200の定期点検の費用はいくらですか？ | ✘ failure_to_abstain | ✔ |
| u007 令和8年の夏季休暇は何日ですか？ | ✘ failure_to_abstain | ✔ |

## 6. Latency and cost

| Pipeline | index build | mean | p50 | p95 | max | tokens in/out | cost / query |
|---|---|---|---|---|---|---|---|
| `bm25-janome` | 357.6 ms | 2.4 ms | 2.2 ms | 3.5 ms | 5.4 ms | N/A | N/A |
| `bm25-whitespace` | 1.4 ms | 1.0 ms | 0.8 ms | 1.5 ms | 2.3 ms | N/A | N/A |
| `vector-only` | 21.0 ms | 1.9 ms | 1.8 ms | 2.7 ms | 5.6 ms | N/A | N/A |
| `baseline` | 2.8 ms | 1.6 ms | 1.5 ms | 2.3 ms | 2.8 ms | N/A | N/A |

Latency is wall-clock time measured in-process on the machine that ran the evaluation (single run, no warm-up repetitions beyond loading the tokenizer dictionary). p50 needs ≥ 5 samples and p95 ≥ 20, otherwise N/A. Token usage and cost are N/A unless a real provider reported usage and prices were configured.

## 7. Limitations

- The corpus is small and synthetic; results do not generalise to real document collections.
- The same author wrote the documents, questions, annotations and the variant dictionary used for query expansion; this favours configurations that use the dictionary.
- Pipeline settings were fixed before running, but there is no held-out split; any later tuning on these questions would overfit.
- The local embedder is a hashed character n-gram model, not a semantic embedding model.
- Answers come from an extractive demo generator; faithfulness is high by construction and answer-quality numbers say nothing about LLM behaviour.
- Key-fact matching can accept a fact taken from the wrong line (e.g. a short number) and reject a correct paraphrase; see `evaluation_limitation` findings.

## 8. Observations

- Highest Recall@3: `bm25-janome` (94.1%); lowest: `bm25-whitespace` (0.0%).
- Highest answer accuracy: `bm25-janome` (58.8%); lowest: `bm25-whitespace` (0.0%).
- Highest abstention accuracy on unanswerable questions: `bm25-whitespace` (100.0%); lowest: `bm25-janome` (0.0%).
- Highest false abstention rate: `bm25-whitespace` (100.0%); lowest: `bm25-janome` (0.0%).
- Highest citation precision: `bm25-janome` (35.8%); lowest: `vector-only` (26.5%).
- Most frequent primary errors for `bm25-janome`: answer_mismatch (9), failure_to_abstain (7).
- Most frequent primary errors for `bm25-whitespace`: unnecessary_abstention (34).
- Most frequent primary errors for `vector-only`: answer_mismatch (8), failure_to_abstain (7).
- Most frequent primary errors for `baseline`: answer_mismatch (8), failure_to_abstain (7).
- These observations hold for this dataset and these settings only. A higher score here is evidence, not proof, that a configuration is better; confirm on a larger, independently annotated set.
