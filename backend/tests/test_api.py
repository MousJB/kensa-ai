import csv
import io
import json
import time

from tests.fixtures.mini import MINI


def _wait(client, run_id, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        d = client.get(f"/api/evaluations/{run_id}").json()
        if d["status"] in ("completed", "failed"):
            return d
        time.sleep(0.1)
    raise AssertionError("run did not finish")


def test_health_and_openapi(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["database_ok"]
    spec = client.get("/openapi.json").json()
    assert "/api/evaluations" in spec["paths"] and "/api/datasets/import" in spec["paths"]


def test_integrations_default_to_demo_mode(client):
    items = {i["kind"] + ":" + i["name"]: i for i in client.get("/api/integrations").json()}
    llm = next(i for i in items.values() if i["name"].startswith("LLM provider"))
    assert llm["enabled"] is False
    assert any(i["name"] == "Extractive demo generator" and i["enabled"] for i in items.values())
    assert not any(i["name"].startswith("Langfuse") and i["enabled"] for i in items.values())


def test_datasets_listing_and_detail(client):
    ds = client.get("/api/datasets").json()
    assert ds[0]["id"] == "demo-ja-v1" and ds[0]["synthetic"] is True and ds[0]["n_unanswerable"] == 7
    d = client.get("/api/datasets/demo-ja-v1").json()
    assert len(d["documents"]) == 5 and d["questions"][0]["evidence_spans"][0]["start"] >= 0
    assert client.get("/api/datasets/nope").status_code == 404


def test_dataset_validate_import_and_delete(client):
    files = {"file": ("mini.json", json.dumps(MINI, ensure_ascii=False).encode(), "application/json")}
    v = client.post("/api/datasets/validate", files=files).json()
    assert v["valid"] and v["dataset"]["n_questions"] == 3
    r = client.post("/api/datasets/import", files=files)
    assert r.status_code == 201
    assert client.post("/api/datasets/import", files=files).status_code == 409
    assert any(d["id"] == "mini-test" for d in client.get("/api/datasets").json())
    run = client.post("/api/evaluations", json={"dataset_id": "mini-test", "pipelines": ["baseline", "improved"]}).json()
    assert _wait(client, run["id"])["status"] == "completed"
    assert client.delete("/api/datasets/mini-test").status_code == 204
    assert client.delete("/api/datasets/demo-ja-v1").status_code == 400


def test_dataset_upload_rejections(client):
    bad = dict(MINI, questions=[dict(MINI["questions"][0], evidence=[{"doc_id": "d1", "quote": "ない"}])])
    r = client.post("/api/datasets/import", files={"file": ("b.json", json.dumps(bad).encode(), "application/json")})
    assert r.status_code == 422 and "quote not found" in r.json()["errors"][0]
    r = client.post("/api/datasets/validate", files={"file": ("b.txt", b"x", "text/plain")})
    assert r.status_code == 415
    big = b"[" + b" " * 2_100_000 + b"]"
    r = client.post("/api/datasets/validate", files={"file": ("big.json", big, "application/json")})
    assert r.status_code == 413


def test_evaluation_lifecycle_results_and_exports(client):
    r = client.post("/api/evaluations", json={"label": "api-test"})
    assert r.status_code == 202
    run = _wait(client, r.json()["id"])
    assert run["status"] == "completed" and run["summary"]["pipelines"]["improved"]["n_questions"] == 41
    rid = run["id"]

    allr = client.get(f"/api/evaluations/{rid}/results").json()
    assert len(allr) == 82
    only_b = client.get(f"/api/evaluations/{rid}/results", params={"pipeline_id": "improved"}).json()
    assert len(only_b) == 41 and all(x["pipeline_id"] == "improved" for x in only_b)
    una = client.get(f"/api/evaluations/{rid}/results", params={"question_category": "unanswerable"}).json()
    assert len(una) == 14
    fta = client.get(f"/api/evaluations/{rid}/results", params={"error_category": "failure_to_abstain"}).json()
    assert fta and all("failure_to_abstain" in x["error_categories"] for x in fta)

    qa = client.get(f"/api/evaluations/{rid}/questions/q023").json()
    assert [x["pipeline_id"] for x in qa["results"]] == ["baseline", "improved"]
    assert qa["evidence"][0]["doc_title"] and qa["results"][0]["retrieved"][0]["text"]
    assert client.get(f"/api/evaluations/{rid}/questions/zzz").status_code == 404

    exp = json.loads(client.get(f"/api/evaluations/{rid}/export.json").content)
    assert exp["run"]["id"] == rid and len(exp["results"]) == 82

    text = client.get(f"/api/evaluations/{rid}/export.csv").content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 82 and rows[0]["run_id"] == rid
    by_key = {(x["pipeline_id"], x["question_id"]): x for x in exp["results"]}
    for row in rows:
        src = by_key[(row["pipeline_id"], row["question_id"])]
        assert row["answer_correct"] == str(src["scores"]["answer_correct"])
        assert row["question"] == src["question"]

    md = client.get(f"/api/evaluations/{rid}/report.md").text
    assert "Demo mode" in md and "not an LLM" in md and "## 7. Limitations" in md
    assert f"{run['summary']['pipelines']['baseline']['recall_at_3'] * 100:.1f}%" in md

    dash = client.get("/api/dashboard").json()
    assert dash["completed_runs"] == 1 and dash["evaluated_results"] == 82 and dash["mode"] == "demo"
    assert client.delete(f"/api/evaluations/{rid}").status_code == 204
    assert client.get(f"/api/evaluations/{rid}").status_code == 404


def test_evaluation_request_validation(client):
    r = client.post("/api/evaluations", json={"pipelines": []})
    assert r.status_code == 422 and r.json()["errors"]
    assert client.post("/api/evaluations", json={"pipelines": ["nope"]}).status_code == 400
    assert client.get("/api/evaluations/nope").status_code == 404


def test_report_refused_for_unfinished_run(client, settings):
    from kensa.evaluation.runner import RunRequest, create_run
    db = client.app.state.db
    row = create_run(db, RunRequest(), settings)
    assert client.get(f"/api/evaluations/{row.id}/report.md").status_code == 409


def test_cli_import_run_round_trip(tmp_path, monkeypatch):
    from kensa.cli import import_run, main
    from kensa.config import get_settings
    from kensa.storage.db import Database, ResultRow, RunRow

    monkeypatch.setenv("KENSA_DATABASE_URL", f"sqlite:///{tmp_path}/a.db")
    get_settings.cache_clear()
    try:
        assert main(["run", "--pipelines", "baseline", "--out", str(tmp_path / "out")]) == 0
    finally:
        get_settings.cache_clear()
    payload = json.loads((tmp_path / "out" / "results.json").read_text(encoding="utf-8"))
    db = Database(f"sqlite:///{tmp_path}/b.db")
    db.create_all()
    assert "imported" in import_run(db, payload)
    assert "skipped" in import_run(db, payload)
    with db.session() as s:
        run = s.get(RunRow, payload["run"]["id"])
        assert run is not None and run.summary == payload["run"]["summary"]
        assert s.query(ResultRow).count() == len(payload["results"])


def test_static_dashboard_is_served_when_configured(tmp_path):
    from fastapi.testclient import TestClient

    from kensa.api.main import create_app
    from kensa.config import Settings

    (tmp_path / "runs").mkdir()
    (tmp_path / "index.html").write_text("<p>home</p>", encoding="utf-8")
    (tmp_path / "runs" / "index.html").write_text("<p>runs</p>", encoding="utf-8")
    app = create_app(Settings(environment="test", database_url=f"sqlite:///{tmp_path}/k.db", static_dir=str(tmp_path)))
    with TestClient(app) as c:
        assert "home" in c.get("/").text
        assert "runs" in c.get("/runs/").text
        assert c.get("/api/health").json()["status"] in ("ok", "degraded")


def test_deletes_can_be_disabled_for_public_demo(tmp_path):
    from fastapi.testclient import TestClient

    from kensa.api.main import create_app
    from kensa.config import Settings

    app = create_app(Settings(environment="test", database_url=f"sqlite:///{tmp_path}/k.db", allow_delete=False))
    with TestClient(app) as c:
        assert c.delete("/api/evaluations/whatever").status_code == 403
        assert c.delete("/api/datasets/whatever").status_code == 403
