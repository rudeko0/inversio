"""Проверки того, что сервис не публикует непроверенные схемы."""

from server.core.boolean import funcs_from_map
from server.core.circuit import Circuit
from server.services import synthesis


def test_unverified_algorithm_is_not_recommended(monkeypatch):
    def invalid_dnf(_inverse, _n, m, _options):
        circuit = Circuit(m)
        circuit.outputs = ["y1", "y1"]
        return {"circuit": circuit, "terms": []}

    monkeypatch.setitem(synthesis.ALGO_FNS, "dnf", invalid_dnf)

    result = synthesis.invert(
        2,
        3,
        funcs_from_map([0, 3, 6, 5], 2, 3),
        {
            "algorithms": ["dnf"],
            "cost_model": "gates",
            "use_dc": True,
            "per_output_order": True,
            "limit": 6,
        },
    )

    assert result["recommended"] is None
    assert result["results"][0]["algorithm"] == "dnf"
    assert result["results"][0]["status"] == "error"
    assert result["results"][0]["verify_pass"] < result["results"][0]["verify_total"]


def test_recommendation_prefers_faster_algorithm_when_cost_is_equal():
    results = [
        {
            "algorithm": "dnf",
            "status": "ok",
            "cost": 9,
            "depth": 4,
            "verify_pass": 8,
            "verify_total": 8,
        },
        {
            "algorithm": "qm",
            "status": "ok",
            "cost": 9,
            "depth": 4,
            "verify_pass": 8,
            "verify_total": 8,
        },
    ]

    # ДНФ работает в четыре раза дольше, хотя стоимость схем одинакова.
    elapsed = {"dnf": 1.2, "qm": 0.3}

    assert synthesis._select_recommended(results, elapsed) == "qm"


def test_recommendation_keeps_circuit_cost_primary_over_runtime():
    results = [
        {
            "algorithm": "dnf",
            "status": "ok",
            "cost": 8,
            "depth": 4,
            "verify_pass": 8,
            "verify_total": 8,
        },
        {
            "algorithm": "qm",
            "status": "ok",
            "cost": 9,
            "depth": 3,
            "verify_pass": 8,
            "verify_total": 8,
        },
    ]

    # Более быстрая схема не вытесняет схему с меньшей аппаратной стоимостью.
    elapsed = {"dnf": 1.2, "qm": 0.3}

    assert synthesis._select_recommended(results, elapsed) == "dnf"
