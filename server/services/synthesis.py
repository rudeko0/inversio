"""Прогон трёх алгоритмов и независимая верификация."""

from __future__ import annotations

import logging
import time

from ..core.circuit import cost_of
from ..core.inverse import build_inverse, verify_independent
from ..core.synth_dnf import algo_dnf
from ..core.synth_qm import algo_qm
from ..core.synth_exact import search_exact

logger = logging.getLogger(__name__)

ALGO_FNS = {"dnf": algo_dnf, "qm": algo_qm}


class CollisionError(Exception):
    """Схема необратима."""


def invert(n: int, m: int, anf: list[list[int]], opts: dict) -> dict:
    inv = build_inverse(anf, n)
    if not inv.ok:
        raise CollisionError(
            f"Схема необратима ({inv.reason}): входов {n}, выходов {m}, "
            f"коллизий {len(inv.collisions)}."
        )

    core_opts = {
        "use_dc": opts["use_dc"],
        "per_output": opts["per_output_order"],
        "model": opts["cost_model"],
    }
    wanted = opts.get("algorithms") or ["dnf", "qm", "exact"]

    results: list[dict] = []
    exact_cost = None

    for name in ("dnf", "qm", "exact"):
        if name not in wanted:
            continue

        started = time.perf_counter()
        try:
            if name == "exact":
                raw = search_exact(
                    inv.map, n, m, opts["cost_model"], opts["limit"], True
                )
                circuit, terms = raw.get("circuit"), None
                status, states = raw["status"], raw.get("states")
            else:
                fn = ALGO_FNS[name]
                raw = fn(inv.map, n, m, core_opts)
                circuit, terms, status, states = (
                    raw["circuit"],
                    raw["terms"],
                    "ok",
                    None,
                )
        except Exception as e:
            logger.exception("Ошибка в алгоритме %s", name)
            results.append(
                {
                    "algorithm": name,
                    "status": "error",
                    "time_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            )
            continue

        elapsed = round((time.perf_counter() - started) * 1000, 2)

        if circuit is None:
            results.append(
                {
                    "algorithm": name,
                    "status": status,
                    "time_ms": elapsed,
                    "states": states,
                }
            )
            continue

        metrics = circuit.metrics()
        check = verify_independent(anf, n, circuit)

        entry = {
            "algorithm": name,
            "status": "ok",
            "time_ms": elapsed,
            "cost": cost_of(metrics, opts["cost_model"]),
            **metrics,
            "verify_pass": check["pass"],
            "verify_total": check["total"],
            "netlist": circuit.netlist(),
            "outputs": circuit.outputs,
            "terms": terms,
            "states": states,
        }

        if name == "exact":
            entry["optimal"] = True
            exact_cost = entry["cost"]

        results.append(entry)

    # Пометить эвристики: попали ли в точный минимум
    for entry in results:
        if (
            entry["status"] == "ok"
            and entry["algorithm"] != "exact"
            and exact_cost is not None
        ):
            entry["optimal"] = entry["cost"] <= exact_cost

    ok = [e for e in results if e["status"] == "ok"]
    recommended = (
        min(ok, key=lambda e: (e["cost"], e["depth"]))["algorithm"] if ok else None
    )

    logger.info(
        "Синтез завершён: n=%d, m=%d, алгоритмов=%d, рекомендован=%s",
        n,
        m,
        len(ok),
        recommended,
    )

    return {"results": results, "recommended": recommended}
