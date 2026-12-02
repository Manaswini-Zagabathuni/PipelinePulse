"""Read-only API tests against the seeded in-memory database.

The ``api_client`` fixture seeds the deterministic demo data, so these tests know
the expected totals (3 data sources, 7 datasets, 4 pipelines, 11 steps, 2 runs,
2 quality checks, 2 check results, 1 incident). Entity ids are discovered from
the list endpoints rather than hard-coded, since surrogate keys autoincrement.
"""

from fastapi.testclient import TestClient

V1 = "/api/v1"


def _pipeline_by_name(client: TestClient, name: str) -> dict:
    items = client.get(f"{V1}/pipelines", params={"limit": 100}).json()["items"]
    return next(p for p in items if p["name"] == name)


# --- Health ------------------------------------------------------------------
def test_health_liveness(api_client: TestClient) -> None:
    resp = api_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_health_readiness(api_client: TestClient) -> None:
    resp = api_client.get("/health/ready")
    assert resp.status_code == 200
    assert resp.json()["database"] == "ok"


# --- Data sources ------------------------------------------------------------
def test_list_data_sources(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/data-sources")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 3
    assert {"source_id", "source_name", "source_type", "source_status"} <= body["items"][0].keys()


def test_get_data_source_and_404(api_client: TestClient) -> None:
    source_id = api_client.get(f"{V1}/data-sources").json()["items"][0]["source_id"]
    resp = api_client.get(f"{V1}/data-sources/{source_id}")
    assert resp.status_code == 200
    assert resp.json()["source_id"] == source_id
    assert api_client.get(f"{V1}/data-sources/999999").status_code == 404


# --- Datasets ----------------------------------------------------------------
def test_list_datasets_and_filter(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/datasets")
    assert resp.status_code == 200
    assert resp.json()["total"] == 7

    source_id = api_client.get(f"{V1}/data-sources").json()["items"][0]["source_id"]
    filtered = api_client.get(f"{V1}/datasets", params={"source_id": source_id})
    assert filtered.status_code == 200
    assert filtered.json()["total"] >= 1
    assert all(d["source_id"] == source_id for d in filtered.json()["items"])


def test_dataset_detail_includes_source_and_404(api_client: TestClient) -> None:
    dataset = api_client.get(f"{V1}/datasets").json()["items"][0]
    resp = api_client.get(f"{V1}/datasets/{dataset['dataset_id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"]["source_id"] == dataset["source_id"]
    assert "source_name" in body["source"]
    assert api_client.get(f"{V1}/datasets/999999").status_code == 404


# --- Pagination / malformed ids ---------------------------------------------
def test_pagination_and_bounds(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/datasets", params={"limit": 2, "offset": 0})
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 2
    assert resp.json()["total"] == 7

    assert api_client.get(f"{V1}/datasets", params={"limit": 1000}).status_code == 422
    assert api_client.get(f"{V1}/datasets", params={"limit": 0}).status_code == 422
    assert api_client.get(f"{V1}/datasets", params={"offset": -1}).status_code == 422


def test_malformed_id_returns_422(api_client: TestClient) -> None:
    assert api_client.get(f"{V1}/datasets/not-an-int").status_code == 422


# --- Pipelines ---------------------------------------------------------------
def test_list_and_get_pipeline_detail(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/pipelines")
    assert resp.status_code == 200
    assert resp.json()["total"] == 4

    orders = _pipeline_by_name(api_client, "OrdersETL")
    detail = api_client.get(f"{V1}/pipelines/{orders['pipeline_id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["name"] == "OrdersETL"
    assert len(body["steps"]) == 3
    assert {d["data_role"] for d in body["datasets"]} == {"INPUT", "OUTPUT"}
    assert api_client.get(f"{V1}/pipelines/999999").status_code == 404


def test_pipeline_steps_ordered(api_client: TestClient) -> None:
    orders = _pipeline_by_name(api_client, "OrdersETL")
    resp = api_client.get(f"{V1}/pipelines/{orders['pipeline_id']}/steps")
    assert resp.status_code == 200
    assert [s["step_order"] for s in resp.json()] == [1, 2, 3]
    assert api_client.get(f"{V1}/pipelines/999999/steps").status_code == 404


# --- Pipeline runs -----------------------------------------------------------
def test_pipeline_runs_filter_and_order(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/pipeline-runs")
    assert resp.status_code == 200
    assert resp.json()["total"] == 2
    times = [i["start_time"] for i in resp.json()["items"]]
    assert times == sorted(times, reverse=True)  # newest first

    failed = api_client.get(f"{V1}/pipeline-runs", params={"run_status": "FAILED"})
    assert failed.status_code == 200
    assert failed.json()["total"] == 1
    assert failed.json()["items"][0]["status"] == "FAILED"

    orders = _pipeline_by_name(api_client, "OrdersETL")
    by_pipeline = api_client.get(
        f"{V1}/pipeline-runs", params={"pipeline_id": orders["pipeline_id"]}
    )
    assert all(i["pipeline_id"] == orders["pipeline_id"] for i in by_pipeline.json()["items"])

    assert api_client.get(f"{V1}/pipeline-runs", params={"run_status": "BOGUS"}).status_code == 422


def test_pipeline_runs_subresource_and_duration(api_client: TestClient) -> None:
    orders = _pipeline_by_name(api_client, "OrdersETL")
    resp = api_client.get(f"{V1}/pipelines/{orders['pipeline_id']}/runs")
    assert resp.status_code == 200
    run = resp.json()["items"][0]
    assert run["duration_seconds"] == 240.0  # ok_run: 4 minutes
    assert api_client.get(f"{V1}/pipelines/999999/runs").status_code == 404


def test_get_pipeline_run_404(api_client: TestClient) -> None:
    assert api_client.get(f"{V1}/pipeline-runs/999999").status_code == 404


# --- Quality -----------------------------------------------------------------
def test_quality_checks_and_filter(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/quality-checks")
    assert resp.status_code == 200
    assert resp.json()["total"] == 2
    dataset_id = resp.json()["items"][0]["dataset_id"]
    filtered = api_client.get(f"{V1}/quality-checks", params={"dataset_id": dataset_id})
    assert all(c["dataset_id"] == dataset_id for c in filtered.json()["items"])
    assert api_client.get(f"{V1}/quality-checks/999999").status_code == 404


def test_check_results_filter(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/check-results")
    assert resp.status_code == 200
    assert resp.json()["total"] == 2
    failed = api_client.get(f"{V1}/check-results", params={"result_status": "FAIL"})
    assert failed.json()["total"] == 1
    assert failed.json()["items"][0]["status"] == "FAIL"
    assert failed.json()["items"][0]["failed_rows"] == 126
    assert api_client.get(f"{V1}/check-results/999999").status_code == 404


# --- Incidents ---------------------------------------------------------------
def test_incidents_filter(api_client: TestClient) -> None:
    resp = api_client.get(f"{V1}/incidents")
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    incident = resp.json()["items"][0]
    assert incident["severity"] == "HIGH"
    assert incident["status"] == "OPEN"

    assert api_client.get(f"{V1}/incidents", params={"severity": "HIGH"}).json()["total"] == 1
    assert api_client.get(f"{V1}/incidents", params={"severity": "LOW"}).json()["total"] == 0
    assert api_client.get(f"{V1}/incidents", params={"status": "OPEN"}).json()["total"] == 1
    assert (
        api_client.get(f"{V1}/incidents", params={"run_id": incident["run_id"]}).json()["total"]
        == 1
    )
    assert api_client.get(f"{V1}/incidents/999999").status_code == 404
