# Dataset schema and annotation guide

A Kensa dataset is a set of documents plus annotated questions. Import it from the dashboard
(**Dataset → Import**) or via `POST /api/datasets/import` (multipart file). Files must be UTF-8 `.json`
or `.jsonl`, at most `KENSA_MAX_UPLOAD_BYTES` (default 2 MB). Validation is strict and reports every
problem at once; `POST /api/datasets/validate` checks a file without saving it.

## JSON format

```json
{
  "id": "my-dataset",
  "name": "社内規程QA（サンプル）",
  "version": "1.0.0",
  "language": "ja",
  "synthetic": false,
  "license": "Internal use only",
  "description": "What the documents are and how questions were written.",
  "documents": [
    {"id": "travel", "title": "出張旅費規程", "text": "# 出張旅費規程\n\n## 第4条（宿泊費）\n| 役職 | 東京23区・大阪市 | その他 |\n|---|---|---|\n| 課長 | 14,000円 | 11,000円 |", "doc_type": "社内規程", "source": "optional URL or note"}
  ],
  "questions": [
    {
      "id": "q001",
      "question": "課長が大阪市に出張した場合の宿泊費の上限は？",
      "categories": ["table"],
      "answerable": true,
      "reference_answer": "14,000円です。",
      "key_facts": [["14,000円", "14000円", "1万4000円"]],
      "evidence": [{"doc_id": "travel", "quote": "| 課長 | 14,000円 | 11,000円 |"}],
      "notes": "optional annotator note"
    },
    {
      "id": "u001",
      "question": "海外出張の日当はいくらですか？",
      "categories": ["unanswerable"],
      "answerable": false,
      "reference_answer": "資料に記載がないため回答できません。",
      "key_facts": [],
      "evidence": []
    }
  ]
}
```

## JSONL format

One JSON object per line, each with a `type` of `dataset`, `document` or `question`; other fields are
the same as above.

```jsonl
{"type": "dataset", "id": "my-dataset", "name": "…", "synthetic": false, "license": "…"}
{"type": "document", "id": "travel", "title": "出張旅費規程", "text": "…"}
{"type": "question", "id": "q001", "question": "…", "answerable": true, "reference_answer": "…", "key_facts": [["…"]], "evidence": [{"doc_id": "travel", "quote": "…"}]}
```

## Field reference

| Field | Required | Rules |
|---|---|---|
| `id` (dataset, document, question) | yes | `[A-Za-z0-9_.-]{1,64}`, unique within its list |
| `name`, `license` | yes | Non-empty. State the license of the documents honestly. |
| `synthetic` | yes | `true` if the documents or questions were invented. Shown as a badge everywhere. |
| `version` | no | Default `1.0.0`. Change it whenever content changes; the content hash is stored with each run anyway. |
| `documents[].text` | yes | Plain text or Markdown, ≤ 200,000 characters. Markdown headings, tables and lists are used by structure-aware chunking. Max 200 documents. |
| `questions[].categories` | no | Lowercase slugs. Standard categories are listed in [methodology.md](methodology.md#japanese-specific-question-categories); custom ones are accepted with a warning. |
| `questions[].answerable` | no | Default `true`. |
| `questions[].reference_answer` | yes | A model answer for humans and character F1. |
| `questions[].key_facts` | answerable: yes | List of facts; each fact is a list of accepted surface forms. All facts must appear for an answer to count as correct. |
| `questions[].evidence` | answerable: yes; unanswerable: must be empty | `quote` must be an **exact substring** of the document text, including punctuation and character width. |

Limits: 2,000 questions per dataset; 500 questions per run (`KENSA_MAX_QUESTIONS_PER_RUN`).

## Annotation guide

1. **Write questions the way users ask**, not the way the document is worded. Use the categories to
   make sure variants, era dates, tables and distractors are represented, and keep a `direct` control group.
2. **Evidence is the minimal span that justifies the answer.** Prefer one table row or one sentence.
   If the answer needs two places (e.g. a rule and its exception), add two evidence entries.
   Copy the quote from the document; do not retype it.
3. **Key facts are the checkable core of the answer** (amounts, durations, names, yes/no plus the
   condition). List every surface form you would accept: `14,000円`, `14000円`, `1万4000円`. Keep facts
   specific enough that they do not match unrelated text (a bare `2日` matches many lines).
4. **Unanswerable questions should be plausible.** The best ones are adjacent to the corpus (same topic,
   missing detail), because those are where systems fail to abstain.
5. **Label categories honestly.** A question can have several; do not label something a variant test
   unless the wording actually differs.
6. **Avoid leaking the dictionary.** If a pipeline uses query expansion, variants it knows about should
   not be the only variants in the set; note in `description` who wrote the dictionary and the questions.
7. **Review a sample twice.** Have a second person answer 10–20% of the questions from the documents
   alone and compare with the annotations; record disagreements in `notes`.
8. **Do not include personal or confidential data** unless you are allowed to process it and the deployment
   is private. Uploaded datasets are stored in the configured database.
