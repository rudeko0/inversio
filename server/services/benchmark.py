# server/services/benchmark.py
"""Полный перебор инъекций с эталонной сверкой. Синхронно для 2-2 и 2-3."""

from __future__ import annotations
import time
from itertools import permutations
from ..config import BENCH_REF, BENCH_LABELS
from ..core.synth_dnf import build_dnf, pick_best
from ..core.synth_qm import algo_qm
from ..core.synth_exact import exact_cached

KEYS = [k for k, _ in BENCH_LABELS]


def run_benchmark(case_key: str) -> dict:
    n, m = (int(v) for v in case_key.split("-"))
    rows = {k: {"sum": 0, "cnt": 0, "opt": 0, "wires": 0} for k in KEYS}
    dist: dict[int, int] = {}
    excess: dict[int, int] = {}
    right, left = list(range(m)), list(range(m - 1, -1, -1))
    started = time.perf_counter()
    done = 0

    for perm in permutations(range(1 << m), 1 << n):
        inverse = {perm[x]: x for x in range(len(perm))}
        base = build_dnf(inverse, n, m, None, True)["circuit"]
        dr = build_dnf(inverse, n, m, [right] * n, True)["circuit"]
        dl = build_dnf(inverse, n, m, [left] * n, True)["circuit"]
        best_global = pick_best(
            [{"circuit": base}, {"circuit": dr}, {"circuit": dl}], "gates"
        )["circuit"]
        per_output = [
            build_dnf(
                inverse,
                n,
                m,
                [left if (mask >> i) & 1 else right for i in range(n)],
                True,
            )
            for mask in range(1 << n)
        ]
        best_per = pick_best(per_output, "gates")["circuit"]
        qm = algo_qm(inverse, n, m, {"use_dc": True, "model": "gates"})["circuit"]
        exact = exact_cached(inverse, n, m, 8)

        values = {
            "base": len(base.gates),
            "dr": len(dr.gates),
            "dl": len(dl.gates),
            "bestG": len(best_global.gates),
            "bestP": len(best_per.gates),
            "qm": len(qm.gates),
            "exact": exact,
        }
        for key, value in values.items():
            if value is None:
                continue
            rows[key]["sum"] += value
            rows[key]["cnt"] += 1
            if value == 0:
                rows[key]["wires"] += 1
            if exact is not None and value == exact:
                rows[key]["opt"] += 1
        if exact is not None:
            dist[exact] = dist.get(exact, 0) + 1
            gap = len(best_global.gates) - exact
            excess[gap] = excess.get(gap, 0) + 1
        done += 1

    return _format(case_key, rows, dist, excess, done, time.perf_counter() - started)


def _format(case_key, rows, dist, excess, done, duration) -> dict:
    ref = BENCH_REF[case_key]
    has_exact = rows["exact"]["cnt"] > 0
    out_rows = []
    for key, label in BENCH_LABELS:
        acc = rows[key]
        if not acc["cnt"]:
            out_rows.append(
                {"key": key, "label": label, "count": 0, "total": 0, "avg": 0.0}
            )
            continue
        avg = acc["sum"] / acc["cnt"]
        reference = ref.get(key)
        out_rows.append(
            {
                "key": key,
                "label": label,
                "count": acc["cnt"],
                "total": acc["sum"],
                "avg": round(avg, 3),
                "ref": reference,
                "ref_match": (abs(avg - reference) < 0.02)
                if reference is not None
                else None,
                "optimal_pct": round(100 * acc["opt"] / acc["cnt"], 1)
                if has_exact
                else None,
                "wires": acc["wires"],
            }
        )

    if has_exact:
        g, p, q, e = rows["bestG"], rows["bestP"], rows["qm"], rows["exact"]
        finding = (
            f"Проверено {done} инъекций {case_key.replace('-', '→')}. "
            f"Точный минимум — {e['sum'] / e['cnt']:.3f} элемента в среднем. "
            f"Глобальный выбор ДНФ попадает в минимум в {100 * g['opt'] / g['cnt']:.1f} % случаев, "
            f"порядок по выходам — {100 * p['opt'] / p['cnt']:.1f} %, "
            f"Куайн–Маккласки — {100 * q['opt'] / q['cnt']:.1f} %. "
            f"Схем из одних проводов: истина {e['wires']}, глобальный выбор нашёл {g['wires']}, "
            f"порядок по выходам — {p['wires']}."
        )
        if g["wires"] < e["wires"]:
            finding += (
                f" Разрыв в {e['wires'] - g['wires']} схем закрывается независимым "
                f"порядком упрощения для каждого выхода."
            )
    else:
        finding = f"Проверено {done} преобразований; точный минимум не вычислялся."

    return {
        "case_key": case_key,
        "total": done,
        "duration_s": round(duration, 2),
        "rows": out_rows,
        "exact_distribution": {str(k): v for k, v in sorted(dist.items())},
        "excess_distribution": {str(k): v for k, v in sorted(excess.items())},
        "finding": finding,
    }
