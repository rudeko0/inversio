"""Запуск алгоритмов синтеза и обязательная проверка каждого результата."""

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
ALGORITHM_ORDER = ("dnf", "qm", "exact")


def _select_recommended(
    results: list[dict], elapsed_by_algorithm: dict[str, float]
) -> str | None:
    """Выбрать проверенную схему: стоимость главнее, время — критерий при равенстве.

    Сравнивается полное время perf_counter до округления для отображения в UI.
    Это не позволяет порядку запуска алгоритмов влиять на выбор при одинаковой
    стоимости и глубине.
    """
    verified = [
        entry
        for entry in results
        if entry.get("status") == "ok"
        and entry.get("verify_total", 0) > 0
        and entry.get("verify_pass") == entry.get("verify_total")
        and entry.get("cost") is not None
    ]
    if not verified:
        return None

    return min(
        verified,
        key=lambda entry: (
            entry["cost"],
            elapsed_by_algorithm.get(
                entry["algorithm"], entry.get("time_ms", float("inf"))
            ),
            entry.get("depth", float("inf")),
        ),
    )["algorithm"]


class CollisionError(Exception):
    """Исходное отображение не является инъективным."""


def _error_result(name: str, started: float, **extra) -> dict:
    return {
        "algorithm": name,
        "status": "error",
        "time_ms": round((time.perf_counter() - started) * 1000, 2),
        **extra,
    }


def invert(n: int, m: int, anf: list[list[int]], opts: dict) -> dict:
    """Построить обратные схемы и вернуть только независимо проверенные решения."""
    inverse = build_inverse(anf, n)
    if not inverse.ok:
        raise CollisionError(
            f"Схема необратима ({inverse.reason}): входов {n}, выходов {m}, "
            f"коллизий {len(inverse.collisions)}."
        )

    core_options = {
        "use_dc": opts["use_dc"],
        "per_output": opts["per_output_order"],
        "model": opts["cost_model"],
    }
    requested = opts.get("algorithms") or list(ALGORITHM_ORDER)
    results: list[dict] = []
    elapsed_by_algorithm: dict[str, float] = {}
    exact_cost: int | None = None

    for name in ALGORITHM_ORDER:
        if name not in requested:
            continue

        started = time.perf_counter()
        try:
            if name == "exact":
                raw = search_exact(
                    inverse.map,
                    n,
                    m,
                    opts["cost_model"],
                    opts["limit"],
                    True,
                )
                circuit = raw.get("circuit")
                terms = None
                status = raw["status"]
                states = raw.get("states")
            else:
                raw = ALGO_FNS[name](inverse.map, n, m, core_options)
                circuit = raw["circuit"]
                terms = raw.get("terms")
                status = "ok"
                states = None
        except Exception:
            logger.exception("Ошибка в алгоритме %s", name)
            results.append(_error_result(name, started))
            continue

        elapsed_raw_ms = (time.perf_counter() - started) * 1000
        elapsed_by_algorithm[name] = elapsed_raw_ms
        elapsed = round(elapsed_raw_ms, 2)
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

        # Алгоритм не может объявить собственный результат корректным:
        # проверка всегда выполняется отдельно по исходной АНФ и нетлисту.
        try:
            metrics = circuit.metrics()
            check = verify_independent(anf, n, circuit)
        except Exception:
            logger.exception("Не удалось проверить схему алгоритма %s", name)
            results.append(_error_result(name, started))
            continue

        if check["pass"] != check["total"]:
            logger.error(
                "Алгоритм %s построил некорректную схему: %d/%d наборов",
                name,
                check["pass"],
                check["total"],
            )
            results.append(
                _error_result(
                    name,
                    started,
                    verify_pass=check["pass"],
                    verify_total=check["total"],
                )
            )
            continue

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
            # Это доказанный минимум только среди путей длиной <= limit.
            # Поиск не заявляет глобальный оптимум без снятия ограничения глубины.
            if raw.get("optimal_within_limit"):
                entry["optimal"] = True
                entry["optimal_scope"] = "depth_limit"
                exact_cost = entry["cost"]

        results.append(entry)

    if exact_cost is not None:
        for entry in results:
            if entry["status"] != "ok" or entry["algorithm"] == "exact":
                continue

            # Равенство означает совпадение с минимумом ограниченного поиска.
            # Меньшая стоимость эвристики сама по себе не доказывает ошибку:
            # она могла быть получена схемой, выходящей за ограничение limit.
            entry["optimal"] = entry["cost"] == exact_cost
            if entry["optimal"]:
                entry["optimal_scope"] = "depth_limit"

    verified = [entry for entry in results if entry["status"] == "ok"]
    recommended = _select_recommended(results, elapsed_by_algorithm)

    logger.info(
        "Синтез завершён: n=%d, m=%d, алгоритмов=%d, рекомендован=%s",
        n,
        m,
        len(verified),
        recommended,
    )

    return {"results": results, "recommended": recommended}
