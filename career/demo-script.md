# Demo script (2–3 minutes)

*Setup before recording: backend and dashboard running locally, database empty, browser at
http://localhost:3000, window ~1440×900. Everything shown runs offline; say so.*

**0:00 – Problem (20 s)**
"Kensa AI evaluates RAG systems on Japanese documents. Japanese breaks a lot of RAG defaults: there are no
spaces between words, the same word is written several ways, dates come in Japanese eras, and answers sit in
tables. Kensa measures where a pipeline fails, not just how often."

**0:20 – Run a benchmark (25 s)**
*Click **Run sample benchmark** on the empty overview.*
"This runs two pipelines over 41 questions on a synthetic corpus: a fictional company's expense policy, a printer
manual, work rules. The badge says synthetic, and the answer generator is an extractive demo, not an LLM. The run
takes a few seconds; every output is stored with a fingerprint."

**0:45 – Compare (35 s)**
*Open **Compare**.*
"Pipeline B (structure-aware chunks, Japanese normalization, hybrid retrieval, rerank, abstention) gets Recall@3 of
100% versus 88%, and answer accuracy 68% versus 50%. But look here: B wrongly refuses 18% of answerable questions,
and its index build is far slower. B is not better everywhere." *Point at the per-category chart:*
"orthographic variants and tables improve most; list questions fail for both."

**1:20 – Explain one failure (45 s)**
*Open **Error analysis**, filter to disagreements, open q002.*
"Here B abstained. The evidence row was retrieved at rank 1 (highlighted on the left), but the answer sentence covers
too few query terms for B's threshold. Kensa separates what it observed from its hypothesis, and the hypothesis is
labelled as a guess." *Open q023:* "Here both systems retrieve the right passage but quote the general rule instead of
the exception."

**2:05 – Data and method (25 s)**
*Open **Dataset**, click a question to show highlighted evidence; then **Methodology**.*
"Datasets are JSON or JSONL; evidence quotes must match the document exactly, and import reports every error at once.
All metrics are deterministic code with written definitions and limitations."

**2:30 – Close (15 s)**
*Open a run, click **Report**.*
"Each run exports JSON, CSV and a Markdown report generated only from stored results. Next steps are a larger,
independently annotated dataset and running the same protocol with real LLMs."
