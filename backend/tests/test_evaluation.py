import pytest

from kensa.config import Settings
from kensa.evaluation.classify import classify
from kensa.evaluation.records import QuestionResult, RetrievedRecord, Scores
from kensa.evaluation.runner import RunError, RunRequest, create_run, execute_run
from kensa.storage.db import ResultRow, RunRow


def _run(db, settings, **kw):
    row = create_run(db, RunRequest(**kw), settings)
    execute_run(db, row.id, settings)
    with db.session() as s:
        run = s.get(RunRow, row.id)
        results = [r.data for r in s.query(ResultRow).filter_by(run_id=row.id).order_by(ResultRow.id)]
    return run, results


def test_run_persists_all_results_and_summary(db, settings):
    run, results = _run(db, settings)
    assert run.status == "completed" and run.error is None
    assert run.progress == run.total == 82
    assert len(results) == 82
    s = run.summary["pipelines"]
    assert set(s) == {"baseline", "improved"}
    for b in s.values():
        assert b["n_questions"] == 41 and b["n_answerable"] == 34 and b["n_unanswerable"] == 7
        assert 0 <= b["recall_at_3"] <= 1 and 0 <= b["mrr"] <= 1
        assert b["is_mock"] is True
        # Demo mode reports no token usage or cost instead of inventing them.
        assert b["input_tokens"] is None and b["total_cost_usd"] is None
        assert b["latency"]["p50_ms"] is not None and b["latency"]["p95_ms"] is not None
    pw = run.summary["pairwise"]
    assert pw["both_correct"] + pw["only_baseline"] + pw["only_improved"] + pw["both_wrong"] == 41


def test_summary_matches_per_question_records(db, settings):
    run, results = _run(db, settings)
    for pid, b in run.summary["pipelines"].items():
        rs = [r for r in results if r["pipeline_id"] == pid and r["answerable"]]
        acc = sum(r["scores"]["answer_correct"] for r in rs) / len(rs)
        assert b["answer_accuracy"] == pytest.approx(acc)
        assert b["recall_at_3"] == pytest.approx(sum(r["scores"]["recall_at_3"] for r in rs) / len(rs))


def test_repeated_runs_are_reproducible_except_latency(db, settings):
    r1, res1 = _run(db, settings)
    r2, res2 = _run(db, settings)
    assert r1.fingerprint == r2.fingerprint
    strip = lambda rs: [{k: v for k, v in r.items() if not k.endswith("_ms") and k != "run_id"} for r in rs]  # noqa: E731
    assert strip(res1) == strip(res2)
    for pid in r1.summary["pipelines"]:
        a, b = r1.summary["pipelines"][pid], r2.summary["pipelines"][pid]
        for k in ("recall_at_3", "mrr", "ndcg_at_5", "answer_accuracy", "abstention_accuracy", "error_counts"):
            assert a[k] == b[k]


def test_pipeline_b_abstains_more_on_unanswerable_but_results_are_not_forced(db, settings):
    run, results = _run(db, settings)
    s = run.summary["pipelines"]
    assert s["baseline"]["abstention_accuracy"] == 0.0  # baseline has no abstention channel
    assert s["improved"]["abstention_accuracy"] > 0
    # B must not trivially win everything: it has recorded failures too.
    assert sum(1 for r in results if r["pipeline_id"] == "improved" and not r["scores"]["answer_correct"]) > 0


def test_error_categories_recorded_for_failures(db, settings):
    _, results = _run(db, settings)
    for r in results:
        if not r["scores"]["answer_correct"]:
            assert r["primary_error"] is not None, r["question_id"]
        for e in r["errors"]:
            assert e["observed"], e
    cats = {e["category"] for r in results for e in r["errors"]}
    assert "failure_to_abstain" in cats


def test_subset_and_validation_errors(db, settings):
    run, results = _run(db, settings, question_ids=["q001", "u001"], pipelines=["baseline"])
    assert len(results) == 2 and run.summary["pipelines"]["baseline"]["latency"]["p95_ms"] is None
    with pytest.raises(RunError, match="Unknown question ids"):
        create_run(db, RunRequest(question_ids=["zzz"]), settings)
    with pytest.raises(RunError, match="Unknown pipeline preset"):
        create_run(db, RunRequest(pipelines=["nope"]), settings)
    with pytest.raises(RunError, match="Unknown dataset"):
        create_run(db, RunRequest(dataset_id="nope"), settings)
    with pytest.raises(RunError, match="At most"):
        create_run(db, RunRequest(pipelines=["baseline", "improved", "bm25-janome", "vector-only", "improved-no-rerank"]), settings)


def test_safeguard_limits(db, tmp_path):
    s = Settings(environment="test", database_url=f"sqlite:///{tmp_path}/x.db", max_questions_per_run=10)
    with pytest.raises(RunError, match="limit is 10"):
        create_run(db, RunRequest(), s)
    s2 = Settings(environment="test", database_url=f"sqlite:///{tmp_path}/x.db")
    create_run(db, RunRequest(), s2)  # queued, not executed
    with pytest.raises(RunError, match="already running"):
        create_run(db, RunRequest(), s2)


def test_llm_pipeline_requires_configuration_and_opt_in(db, settings):
    from kensa.pipeline.config import IMPROVED
    llm_cfg = IMPROVED.model_copy(deep=True, update={"id": "improved-llm"})
    llm_cfg.generation.provider = "llm"
    with pytest.raises(RunError, match="none is available"):
        create_run(db, RunRequest(pipelines=[llm_cfg]), settings)
    configured = settings.model_copy(update={"llm_provider": "openai_compatible", "llm_model": "m",
                                             "llm_base_url": "http://127.0.0.1:9"})
    with pytest.raises(RunError, match="allow_external_providers"):
        create_run(db, RunRequest(pipelines=[llm_cfg]), configured)


def test_unreachable_llm_is_recorded_per_question(db, settings):
    from kensa.pipeline.config import IMPROVED
    llm_cfg = IMPROVED.model_copy(deep=True, update={"id": "improved-llm"})
    llm_cfg.generation.provider = "llm"
    configured = settings.model_copy(update={"llm_provider": "openai_compatible", "llm_model": "m",
                                             "llm_base_url": "http://127.0.0.1:9", "llm_timeout_s": 2.0})
    row = create_run(db, RunRequest(pipelines=[llm_cfg], question_ids=["q001", "u001"],
                                    allow_external_providers=True), configured)
    execute_run(db, row.id, configured)
    with db.session() as s:
        run = s.get(RunRow, row.id)
        results = [r.data for r in s.query(ResultRow).filter_by(run_id=row.id)]
    assert run.status == "completed"
    assert run.summary["pipelines"]["improved-llm"]["provider_errors"] == 2
    assert all(r["primary_error"] == "provider_error" for r in results)
    assert all(not r["scores"]["answer_correct"] for r in results)


def _result(**kw):
    base = dict(run_id="r", pipeline_id="p", question_id="q", question="?", categories=[], answerable=True,
                reference_answer="ref", key_facts=[["x"]], evidence=[], query_text="", expansions=[], retrieved=[],
                answer="a", citations=[], abstained=False, evidence_score=0.9, source_chunk_ids=[], provider="x",
                model="x", is_mock=True, scores=Scores(answer_correct=False, gold_rank=None, gold_in_context=False,
                                                         key_fact_recall=0.0, char_f1=0.0),
                retrieval_ms=1, rerank_ms=0, generation_ms=1, total_ms=2)
    base.update(kw)
    return QuestionResult(**base)


def _rec(cid, rank, relevant, in_context=True):
    return RetrievedRecord(chunk_id=cid, doc_id="d", doc_title="t", section=None, start=0, end=1, text="t",
                           rank=rank, score=1.0, in_context=in_context, cited=False, relevant=relevant)


def test_classification_rules():
    assert classify(_result(answerable=False), 1000)[0].category == "failure_to_abstain"
    assert classify(_result(abstained=True), 1000)[0].category == "unnecessary_abstention"
    assert classify(_result(retrieved=[_rec("c1", 1, False)]), 1000)[0].category == "retrieval_miss"
    poor = _result(retrieved=[_rec("c1", 1, False), _rec("c2", 5, True, in_context=False)],
                   scores=Scores(answer_correct=False, gold_rank=5, gold_in_context=False, key_fact_recall=0, char_f1=0))
    assert classify(poor, 1000)[0].category == "poor_ranking"
    distracted = _result(retrieved=[_rec("c1", 1, True), _rec("c2", 2, False)], source_chunk_ids=["c2"],
                         scores=Scores(answer_correct=False, gold_rank=1, gold_in_context=True, key_fact_recall=0, char_f1=0))
    assert classify(distracted, 1000)[0].category == "irrelevant_context"
    mismatch = _result(retrieved=[_rec("c1", 1, True)], source_chunk_ids=["c1"],
                       scores=Scores(answer_correct=False, gold_rank=1, gold_in_context=True, key_fact_recall=0, char_f1=0.7))
    cats = [f.category for f in classify(mismatch, 1000)]
    assert cats[0] == "answer_mismatch" and "evaluation_limitation" in cats
    slow = _result(answerable=False, abstained=True, scores=Scores(answer_correct=True), total_ms=5000)
    assert [f.category for f in classify(slow, 1000)] == ["excessive_latency"]
    cit = _result(scores=Scores(answer_correct=True, gold_rank=1, citation_hit=False, faithfulness=0.5,
                                faithfulness_details=[{"claim": "x", "supported": False}]))
    assert {f.category for f in classify(cit, 1000)} == {"incorrect_citation", "unsupported_claim"}
    ok = _result(scores=Scores(answer_correct=True, gold_rank=1, citation_hit=True, faithfulness=1.0))
    assert classify(ok, 1000) == []
