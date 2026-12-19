# server/core/synth_qm.py
"""Алгоритм 2: двухуровневая минимизация Куайна–Маккласки с don't care."""

from __future__ import annotations
from collections import deque
from functools import lru_cache
from itertools import product
from .boolean import popcount
from .circuit import Circuit, zero_const
from .synth_dnf import pick_best


@lru_cache(maxsize=8)
def cubes_of(m: int):
    """Все 3^m кубов: (mask, pattern, точки)."""
    out = []
    for mask in range(1 << m):
        for pat in range(1 << m):
            if pat & mask != pat:
                continue
            points = tuple(y for y in range(1 << m) if (y & mask) == pat)
            out.append((mask, pat, points))
    return tuple(out)


@lru_cache(maxsize=8192)
def covers_for(on: tuple, off: tuple, m: int, cap: int = 6):
    """Минимальные покрытия он-множества простыми импликантами, не задевающими off."""
    on_set, off_set = frozenset(on), frozenset(off)
    valid = [
        (mk, pt, tuple(y for y in pts if y in on_set))
        for mk, pt, pts in cubes_of(m)
        if not any(y in off_set for y in pts) and any(y in on_set for y in pts)
    ]
    primes = [
        (mk, pt, cov)
        for i, (mk, pt, cov) in enumerate(valid)
        if not any(
            j != i and (mk & mk2) == mk2 and (pt & mk2) == pt2 and mk2 != mk
            for j, (mk2, pt2, _) in enumerate(valid)
        )
    ]
    queue = deque([(frozenset(), ())])
    seen = {frozenset(): (0, 0)}
    best, results = None, []
    while queue:
        covered, chosen = queue.popleft()
        cost = (len(chosen), sum(popcount(mk) for mk, _, _ in chosen))
        if covered == on_set:
            if best is None or cost < best:
                best, results = cost, [chosen]
            elif cost == best and len(results) < cap:
                results.append(chosen)
            continue
        if best is not None and cost >= best:
            continue
        for mk, pt, cov in primes:
            new_covered = covered | frozenset(cov)
            if new_covered == covered:
                continue
            new_cost = (len(chosen) + 1, cost[1] + popcount(mk))
            prev = seen.get(new_covered)
            if prev is not None and prev <= new_cost:
                continue
            seen[new_covered] = new_cost
            queue.append((new_covered, chosen + ((mk, pt, cov),)))
    return tuple(results) if results else ((),)


def build_from_covers(covers, m: int) -> dict:
    circuit = Circuit(m)
    terms = []
    for cover in covers:
        output, per_output = None, []
        for cube in cover:
            mask, pattern = cube[0], cube[1]
            per_output.append({"mask": mask, "pat": pattern})
            term = None
            for j in range(m):
                flag = 1 << (m - 1 - j)
                if mask & flag:
                    literal = f"y{j + 1}"
                    if not pattern & flag:
                        literal = circuit.gate("НЕ", literal)
                    term = literal if term is None else circuit.gate("И", term, literal)
            output = term if output is None else circuit.gate("ИЛИ", output, term)
        terms.append(per_output)
        circuit.outputs.append(output if output is not None else zero_const(circuit))
    return {"circuit": circuit, "terms": terms}


def algo_qm(inverse: dict[int, int], n: int, m: int, opts: dict) -> dict:
    use_dc = opts.get("use_dc", True)
    model = opts.get("model", "gates")
    universe = range(1 << m)
    per_output = []
    for i in range(n):
        bit = 1 << (n - 1 - i)
        on = tuple(sorted(y for y, x in inverse.items() if x & bit))
        on_set = set(on)
        off = (
            tuple(sorted(y for y, x in inverse.items() if not x & bit))
            if use_dc
            else tuple(y for y in universe if y not in on_set)
        )
        per_output.append(covers_for(on, off, m, 6))
    combos = list(product(*per_output))
    if len(combos) > 24:
        step = max(1, len(combos) // 24)
        combos = combos[::step][:24]
    return pick_best([build_from_covers(cb, m) for cb in combos], model)
