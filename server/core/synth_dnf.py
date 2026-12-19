# server/core/synth_dnf.py
"""Алгоритм 1: СДНФ по достижимым единицам с удалением литералов."""

from __future__ import annotations
from .circuit import Circuit, cost_of, zero_const


def build_dnf(
    inverse: dict[int, int], n: int, m: int, orders=None, use_dc: bool = True
) -> dict:
    """orders — список порядков удаления переменных, по одному на каждый выход."""
    circuit = Circuit(m)
    all_terms = []
    universe = range(1 << m)
    for i in range(n):
        bit = 1 << (n - 1 - i)
        positive = [y for y, x in inverse.items() if x & bit]
        negative = [y for y, x in inverse.items() if not x & bit]
        positive_set = set(positive)
        off = negative if use_dc else [y for y in universe if y not in positive_set]
        order = orders[i] if orders is not None else None
        terms: list[tuple[int, int]] = []
        for y in positive:
            if order is not None and any((y & mask) == pat for mask, pat in terms):
                continue
            mask = (1 << m) - 1
            if order is not None:
                for j in order:
                    smaller = mask ^ (1 << j)
                    if all((z & smaller) != (y & smaller) for z in off):
                        mask = smaller
            terms.append((mask, y & mask))
        all_terms.append([{"mask": mk, "pat": pt} for mk, pt in terms])
        output = None
        for mask, pattern in terms:
            term = None
            for j in range(m):
                flag = 1 << (m - 1 - j)
                if mask & flag:
                    literal = f"y{j + 1}"
                    if not pattern & flag:
                        literal = circuit.gate("НЕ", literal)
                    term = literal if term is None else circuit.gate("И", term, literal)
            output = term if output is None else circuit.gate("ИЛИ", output, term)
        circuit.outputs.append(output if output is not None else zero_const(circuit))
    return {"circuit": circuit, "terms": all_terms}


def pick_best(candidates: list[dict], model: str = "gates") -> dict:
    best, best_cost = None, None
    for cand in candidates:
        value = cost_of(cand["circuit"].metrics(), model)
        if best_cost is None or value < best_cost:
            best, best_cost = cand, value
    return best


def algo_dnf(inverse: dict[int, int], n: int, m: int, opts: dict) -> dict:
    use_dc = opts.get("use_dc", True)
    per_output = opts.get("per_output", True)
    model = opts.get("model", "gates")
    right, left = list(range(m)), list(range(m - 1, -1, -1))
    candidates = [build_dnf(inverse, n, m, None, use_dc)]
    if per_output:
        # Независимый порядок для каждого выхода: именно это чинит пропуск 82 из 90.
        for mask in range(1 << n):
            orders = [left if (mask >> i) & 1 else right for i in range(n)]
            candidates.append(build_dnf(inverse, n, m, orders, use_dc))
    else:
        candidates.append(build_dnf(inverse, n, m, [right] * n, use_dc))
        candidates.append(build_dnf(inverse, n, m, [left] * n, use_dc))
    return pick_best(candidates, model)
