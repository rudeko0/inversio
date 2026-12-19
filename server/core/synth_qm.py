"""Алгоритм 2: классический Куайна–Маккласки с безразличными наборами.

Четыре стадии:
1. find_primes — итеративное слияние минтермов в простые импликанты
2. build_chart — таблица: простые импликанты × столбцы (единицы on)
3. select_essential — эссенциальные простые (единственные держатели столбца)
4. petrick — метод Петрика для докрытия оставшихся столбцов
"""

from __future__ import annotations

from itertools import product

from .boolean import popcount
from .circuit import Circuit, zero_const
from .constants import GateOp
from .synth_dnf import pick_best


def try_merge(first: tuple[int, int], second: tuple[int, int]):
    """Слить два куба, отличающиеся ровно одной переменной."""
    keep1, pat1 = first
    keep2, pat2 = second
    if keep1 != keep2:
        return None
    diff = pat1 ^ pat2
    if popcount(diff) != 1:
        return None
    return keep1 & ~diff, pat1 & ~diff


def find_primes(minterms: list[tuple[int, int]]):
    """Простые импликанты итеративным слиянием."""
    primes = []
    level = sorted(set(minterms))

    while level:
        merged = set()
        next_level = set()

        for i, first in enumerate(level):
            for second in level[i + 1 :]:
                cube = try_merge(first, second)
                if cube is None:
                    continue
                merged.add(first)
                merged.add(second)
                next_level.add(cube)

        # Куб, который ни с кем не слился — простая импликанта
        primes.extend(cube for cube in level if cube not in merged)
        level = sorted(next_level)

    return primes


def build_chart(primes, on_points, m: int):
    """Таблица простых импликант: какие on-точки покрывает каждая."""
    chart = []
    for keep, pattern in primes:
        covered = frozenset(y for y in on_points if (y & keep) == pattern)
        if covered:
            chart.append(((keep, pattern), covered))
    return chart


def select_essential(chart, on_points):
    """Эссенциальные простые и непокрытые столбцы."""
    columns_of = dict(chart)
    essential = set()

    for point in on_points:
        holders = [cube for cube, covered in chart if point in covered]
        if len(holders) == 1:
            essential.add(holders[0])

    covered = set()
    for cube in essential:
        covered |= columns_of[cube]

    remaining = [point for point in on_points if point not in covered]
    return essential, remaining


def _absorb(terms):
    """Закон поглощения: A ∨ (A ∧ B) = A."""
    kept = []
    for term in sorted(terms, key=len):
        if not any(prev <= term for prev in kept):
            kept.append(term)
    return kept


def petrick(chart, remaining):
    """Метод Петрика: все минимальные докрытия оставшихся столбцов."""
    combinations = [frozenset()]

    for point in remaining:
        clause = [cube for cube, covered in chart if point in covered]
        expanded = [term | {cube} for term in combinations for cube in clause]
        combinations = _absorb(expanded)

    return combinations


def cover_cost(cover) -> tuple[int, int]:
    """Стоимость покрытия: (число кубов, суммарные литералы)."""
    return len(cover), sum(popcount(keep) for keep, _ in cover)


def minimize_function(on_points, off_points, m: int, cap: int = 6):
    """Все покрытия минимальной стоимости для одной выходной функции."""
    if not on_points:
        return [[]]

    universe = set(range(1 << m))
    dont_care = universe - set(on_points) - set(off_points)
    full = (1 << m) - 1

    # Don't care участвуют в слияниях, но не станут столбцами таблицы
    minterms = [(full, y) for y in set(on_points) | dont_care]

    chart = build_chart(find_primes(minterms), on_points, m)
    essential, remaining = select_essential(chart, on_points)
    variants = petrick(chart, remaining) if remaining else [frozenset()]

    covers = [sorted(essential | variant) for variant in variants]
    covers.sort(key=cover_cost)
    best = cover_cost(covers[0])
    return [cover for cover in covers if cover_cost(cover) == best][:cap]


def build_circuit(covers, m: int) -> dict:
    """Двухуровневая схема из готовых покрытий."""
    circuit = Circuit(m)
    terms = []

    for cover in covers:
        output = None
        per_output = []

        for keep, pattern in cover:
            per_output.append({"mask": keep, "pat": pattern})
            term = None

            for j in range(m):
                flag = 1 << (m - 1 - j)
                if not keep & flag:
                    continue
                literal = f"y{j + 1}"
                if not pattern & flag:
                    literal = circuit.gate(GateOp.NOT, literal)
                term = (
                    literal if term is None else circuit.gate(GateOp.AND, term, literal)
                )

            output = term if output is None else circuit.gate(GateOp.OR, output, term)

        terms.append(per_output)
        circuit.outputs.append(output if output is not None else zero_const(circuit))

    return {"circuit": circuit, "terms": terms}


def algo_qm(inverse: dict[int, int], n: int, m: int, opts: dict) -> dict:
    """Куайна–Маккласки по каждому выходу + перебор комбинаций покрытий."""
    use_dc = opts.get("use_dc", True)
    model = opts.get("model", "gates")
    universe = list(range(1 << m))

    per_output = []
    for i in range(n):
        bit = 1 << (n - 1 - i)
        on = [y for y, x in inverse.items() if x & bit]

        if use_dc:
            off = [y for y, x in inverse.items() if not x & bit]
        else:
            on_set = set(on)
            off = [y for y in universe if y not in on_set]

        per_output.append(minimize_function(on, off, m))

    combos = list(product(*per_output))
    if len(combos) > 24:
        step = max(1, len(combos) // 24)
        combos = combos[::step][:24]

    return pick_best([build_circuit(combo, m) for combo in combos], model)
