// Typed client for the Kensa FastAPI backend.

export const API_BASE = (process.env.NEXT_PUBLIC_KENSA_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string, public details: string[] = []) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api${path}`, { cache: "no-store", ...init });
  } catch {
    throw new ApiError(0, `Cannot reach the Kensa API at ${API_BASE}. Is the backend running?`);
  }
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    let details: string[] = [];
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      if (Array.isArray(body.errors)) details = body.errors;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, msg, details);
  }
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") ?? "";
  return (ct.includes("json") ? res.json() : res.text()) as Promise<T>;
}

export const downloadUrl = (path: string) => `${API_BASE}/api${path}`;

export type Latency = { n: number; mean_ms: number | null; p50_ms: number | null; p95_ms: number | null; max_ms: number | null };

export type MetricBlock = {
  n_questions: number;
  n_answerable: number;
  n_unanswerable: number;
  recall_at_1: number | null;
  recall_at_3: number | null;
  recall_at_5: number | null;
  mrr: number | null;
  ndcg_at_5: number | null;
  answer_accuracy: number | null;
  overall_accuracy: number | null;
  key_fact_recall: number | null;
  exact_match_rate: number | null;
  char_f1: number | null;
  faithfulness: number | null;
  citation_precision: number | null;
  citation_hit_rate: number | null;
  abstention_accuracy: number | null;
  false_abstention_rate: number | null;
};

export type PipelineSummary = MetricBlock & {
  pipeline_name: string;
  is_mock: boolean;
  provider: string | null;
  model: string | null;
  latency: Latency;
  retrieval_latency: Latency;
  generation_latency: Latency;
  index_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_cost_usd: number | null;
  cost_per_query_usd: number | null;
  provider_errors: number;
  error_counts: Record<string, number>;
  primary_error_counts: Record<string, number>;
  by_category: Record<string, MetricBlock>;
};

export type PipelineConfig = {
  id: string;
  name: string;
  description: string;
  chunking: { strategy: string; chunk_size: number; overlap: number };
  normalization: Record<string, boolean>;
  query_expansion: boolean;
  retrieval: { mode: string; tokenizer: string; top_k: number; candidate_k: number; rrf_k: number };
  rerank: { enabled: boolean; method: string; min_relative_score: number };
  generation: { provider: string; abstain: boolean; min_evidence_score: number; citation_mode: string; max_answer_units: number };
};

export type Run = {
  id: string;
  label: string | null;
  status: "queued" | "running" | "completed" | "failed";
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
  dataset_id: string;
  dataset_version: string;
  dataset_hash: string;
  fingerprint: string;
  pipeline_ids: string[];
  pipelines: PipelineConfig[];
  settings: {
    question_ids: string[];
    latency_threshold_ms: number;
    allow_external_providers: boolean;
    embedder: string;
    generators: Record<string, string>;
    vector_store: string;
    kensa_version: string;
  };
  progress: number;
  total: number;
  error: string | null;
  summary?: { pipelines: Record<string, PipelineSummary>; pairwise?: Record<string, string | number> } | null;
};

export type ResultRowCompact = {
  question_id: string;
  pipeline_id: string;
  question: string;
  categories: string[];
  answerable: boolean;
  answer: string;
  abstained: boolean;
  answer_correct: boolean;
  gold_rank: number | null;
  recall_at_3: number | null;
  citation_hit: boolean | null;
  faithfulness: number | null;
  primary_error: string | null;
  error_categories: string[];
  total_ms: number;
  is_mock: boolean;
  cost_usd: number | null;
};

export type EvidenceSpan = {
  doc_id: string;
  start: number;
  end: number;
  section: string | null;
  quote: string;
  doc_title?: string;
  context_before?: string;
  context_after?: string;
};

export type Retrieved = {
  chunk_id: string;
  doc_id: string;
  doc_title: string;
  section: string | null;
  start: number;
  end: number;
  text: string;
  rank: number;
  score: number;
  bm25_rank: number | null;
  vector_rank: number | null;
  rerank_score: number | null;
  in_context: boolean;
  cited: boolean;
  relevant: boolean;
};

export type ErrorFinding = { category: string; observed: string[]; hypothesis: string | null };

export type FullResult = {
  pipeline_id: string;
  question_id: string;
  answer: string;
  citations: string[];
  abstained: boolean;
  evidence_score: number | null;
  source_chunk_ids: string[];
  provider: string;
  model: string;
  is_mock: boolean;
  query_text: string;
  expansions: string[];
  retrieved: Retrieved[];
  scores: {
    recall_at_1: number | null;
    recall_at_3: number | null;
    mrr: number | null;
    gold_rank: number | null;
    gold_in_context: boolean | null;
    key_fact_recall: number | null;
    answer_correct: boolean;
    char_f1: number | null;
    faithfulness: number | null;
    faithfulness_details: { claim: string; support: number; supported: boolean }[];
    citation_precision: number | null;
    citation_hit: boolean | null;
  };
  retrieval_ms: number;
  rerank_ms: number;
  generation_ms: number;
  total_ms: number;
  input_tokens: number | null;
  output_tokens: number | null;
  cost_usd: number | null;
  provider_error: string | null;
  errors: ErrorFinding[];
  primary_error: string | null;
};

export type QuestionAnalysis = {
  run_id: string;
  question_id: string;
  question: string;
  categories: string[];
  answerable: boolean;
  reference_answer: string;
  key_facts: string[][];
  evidence: EvidenceSpan[];
  prev_question_id: string | null;
  next_question_id: string | null;
  results: FullResult[];
};

export type DatasetSummary = {
  id: string;
  name: string;
  version: string;
  language: string;
  synthetic: boolean;
  license: string;
  description: string;
  builtin: boolean;
  n_documents: number;
  n_questions: number;
  n_unanswerable: number;
  categories: Record<string, number>;
  content_hash: string;
};

export type DatasetDetail = {
  id: string;
  name: string;
  version: string;
  synthetic: boolean;
  license: string;
  description: string;
  documents: { id: string; title: string; text: string; doc_type: string | null }[];
  questions: {
    id: string;
    question: string;
    categories: string[];
    answerable: boolean;
    reference_answer: string;
    key_facts: string[][];
    notes: string | null;
    evidence_spans: EvidenceSpan[];
  }[];
  summary: DatasetSummary;
};

export type ValidationReport = { valid: boolean; errors: string[]; warnings: string[]; dataset: DatasetSummary | null };

export type Integration = { name: string; kind: string; enabled: boolean; detail: string; external: boolean };

export type Taxonomy = { question_categories: Record<string, string>; error_categories: Record<string, string> };

export type Dashboard = {
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  active_runs: number;
  evaluated_results: number;
  distinct_questions: number;
  latest_run: Run | null;
  recent_runs: Run[];
  trend: { run_id: string; created_at: string; label: string | null; pipelines: Record<string, { answer_accuracy: number | null; recall_at_3: number | null; overall_accuracy: number | null }> }[];
  mode: "demo" | "llm_available";
};
