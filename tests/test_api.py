"""Интеграционные тесты HTTP-слоя на изолированной базе."""

import pytest
from fastapi.testclient import TestClient

import server.db as db
from server.main import app
from server.core.boolean import funcs_from_map

CASE_2_2_TOTAL = 24
CASE_2_2_EXACT_SUM = 80
CASE_2_2_DISTRIBUTION = {0: 2, 1: 4, 2: 2, 4: 8, 5: 8}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init()
    with TestClient(app) as c:
        yield c


def payload(name="Тест", n=2, m=3, mapping=(0, 3, 6, 5)):
    return {"name": name, "n": n, "m": m, "anf": funcs_from_map(list(mapping), n, m)}


def test_create_read_update_delete(client):
    created = client.post("/api/circuits", json=payload())
    assert created.status_code == 201
    cid = created.json()["id"]

    assert client.get(f"/api/circuits/{cid}").json()["name"] == "Тест"
    assert len(client.get("/api/circuits").json()) == 1

    updated = client.put(f"/api/circuits/{cid}", json=payload(name="Переименовано"))
    assert updated.status_code == 200 and updated.json()["name"] == "Переименовано"

    assert client.delete(f"/api/circuits/{cid}").status_code == 204
    assert client.get(f"/api/circuits/{cid}").status_code == 404
    assert client.delete(f"/api/circuits/{cid}").status_code == 404


def test_validation_rejects_bad_shape(client):
    bad = payload()
    bad["anf"] = [[0, 1]]
    assert client.post("/api/circuits", json=bad).status_code == 422

    bad = payload()
    bad["anf"][0][0] = 7
    assert client.post("/api/circuits", json=bad).status_code == 422

    bad = payload()
    bad["n"] = 9
    assert client.post("/api/circuits", json=bad).status_code == 422


def test_analysis_of_invertible_circuit(client):
    cid = client.post("/api/circuits", json=payload()).json()["id"]
    data = client.get(f"/api/circuits/{cid}/analysis").json()
    assert data["injective"] is True
    assert data["unreachable_count"] == 4
    assert data["affine"] is True and data["rank_gf2"] == 2
    assert len(data["forward_table"]) == 4 and len(data["inverse_table"]) == 4


def test_analysis_of_collision(client):
    cid = client.post(
        "/api/circuits", json=payload(name="Коллизия", m=2, mapping=(0, 1, 1, 3))
    ).json()["id"]
    data = client.get(f"/api/circuits/{cid}/analysis").json()
    assert data["injective"] is False
    assert data["collisions"][0]["x"] == ["01", "10"]


def test_invert_returns_three_verified_algorithms(client):
    cid = client.post("/api/circuits", json=payload()).json()["id"]
    response = client.post(
        f"/api/circuits/{cid}/invert",
        json={
            "algorithms": ["dnf", "qm", "exact"],
            "cost_model": "gates",
            "use_dc": True,
            "per_output_order": True,
            "limit": 6,
        },
    )
    assert response.status_code == 200
    results = response.json()["results"]
    assert {r["algorithm"] for r in results} == {"dnf", "qm", "exact"}
    for r in results:
        assert r["status"] == "ok"
        assert r["verify_pass"] == r["verify_total"] == 4
    by = {r["algorithm"]: r for r in results}
    assert by["dnf"]["cost"] == 0 and by["qm"]["cost"] == 0 and by["exact"]["cost"] == 0
    assert by["exact"]["optimal"] is True
    assert by["exact"]["optimal_scope"] == "depth_limit"
    assert by["dnf"]["optimal"] is True
    assert by["qm"]["optimal"] is True


def test_invert_rejects_non_invertible(client):
    cid = client.post(
        "/api/circuits", json=payload(name="Коллизия", m=2, mapping=(0, 1, 1, 3))
    ).json()["id"]
    response = client.post(f"/api/circuits/{cid}/invert", json={"algorithms": ["dnf"]})
    assert response.status_code == 422


def test_cost_model_changes_exact_search(client):
    cid = client.post(
        "/api/circuits", json=payload(name="Отчёт", m=2, mapping=(1, 3, 2, 0))
    ).json()["id"]
    gates = client.post(
        f"/api/circuits/{cid}/invert",
        json={"algorithms": ["exact"], "cost_model": "gates", "limit": 8},
    ).json()
    binary = client.post(
        f"/api/circuits/{cid}/invert",
        json={"algorithms": ["exact"], "cost_model": "binary", "limit": 8},
    ).json()
    assert gates["results"][0]["cost"] == 5
    assert binary["results"][0]["cost"] == 3


def test_benchmark_matches_reference(client):
    data = client.post("/api/benchmarks", json={"case_key": "2-2"}).json()
    assert data["total"] == CASE_2_2_TOTAL

    rows = {r["key"]: r for r in data["rows"]}
    assert rows["dnf_no_simplify"]["avg"] == 7.0
    assert rows["dnf_no_simplify"]["ref_match"] is True

    assert rows["exact"]["total"] == CASE_2_2_EXACT_SUM
    assert data["exact_distribution"] == {
        str(k): v for k, v in CASE_2_2_DISTRIBUTION.items()
    }


def test_missing_circuit_returns_404(client):
    assert client.get("/api/circuits/nope/analysis").status_code == 404
    assert (
        client.post(
            "/api/circuits/nope/invert", json={"algorithms": ["dnf"]}
        ).status_code
        == 404
    )


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.slow
def test_qm_benchmark_reference_2_to_3(client):
    data = client.post("/api/benchmarks", json={"case_key": "2-3"}).json()
    assert data["total"] == 1680
    rows = {row["key"]: row for row in data["rows"]}
    assert rows["qm"]["total"] == 5712
    assert rows["qm"]["avg"] == 3.4
    assert rows["qm"]["ref_match"] is True
