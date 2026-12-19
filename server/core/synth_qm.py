"""Алгоритм 2: классический Куайн–Маккласки с безразличными наборами.

Стадии ровно учебные, каждая в своей функции:

  1. `find_primes`        — минтермы on-множества и don't care сливаются
                            попарно в кубы; кубы, которые ни во что не
                            слились, и есть простые импликанты;
  2. `build_chart`        — таблица простых импликант: строки — простые,
                            столбцы — точки on-множества (don't care не
                            столбцы: покрывать их не требуется);
  3. `select_essential`   — эссенциальные простые, то есть единственные
                            держатели какого-то столбца, берутся в покрытие
                            безусловно;
  4. `petrick`            — метод Петрика докрывает оставшиеся столбцы:
                            произведение сумм «для каждого столбца ИЛИ его
                            простых» раскрывается в сумму произведений с
                            абсорбцией.

Куб — пара (keep, pattern): keep — маска фиксированных переменных, pattern —
их значения. Прочерк из классической записи — это нулевой бит в keep.
"""

from __future__ import annotations

from itertools import product

from .boolean import popcount
from .circuit import Circuit, zero_const
from .synth_dnf import pick_best


# ---------------------------------------------------------------- кубы


def try_merge(first: tuple[int, int], second: tuple[int, int]):
    """Слить два куба, отличающиеся ровно одной переменной.

    Возвращает новый куб или None. Слияние возможно, только когда наборы
    фиксированных переменных совпадают, а значения расходятся ровно в одном
    бите: эта переменная становится прочерком.
    """
    keep1, pat1 = first
    keep2, pat2 = second
    if keep1 != keep2:
        return None
    diff = pat1 ^ pat2
    if popcount(diff) != 1:
        return None
    return keep1 & ~diff, pat1 & ~diff


def find_primes(minterms: list[tuple[int, int]]):
    """Простые импликанты итеративным слиянием (стадии 1 метода)."""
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
        # Куб, который ни с кем не слился, дальше расти не может: это простая.
        primes.extend(cube for cube in level if cube not in merged)
        level = sorted(next_level)
    return primes


# ------------------------------------------------- таблица и её разбор


def build_chart(primes, on_points, m: int):
    """Строки таблицы: для каждой простой импликанты — покрытые ею единицы.

    Простые, состоящие целиком из don't care, в таблицу не попадают: такой
    куб не покрывает ни одной обязательной единицы и бесполезен.
    """
    chart = []
    for keep, pattern in primes:
        covered = frozenset(y for y in on_points if (y & keep) == pattern)
        if covered:
            chart.append(((keep, pattern), covered))
    return chart


def select_essential(chart, on_points):
    """Эссенциальные простые и столбцы, которые остались непокрытыми."""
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
    """Закон поглощения: комбинация, содержащая другую, отбрасывается."""
    kept = []
    for term in sorted(terms, key=len):
        if not any(prev <= term for prev in kept):
            kept.append(term)
    return kept


def petrick(chart, remaining):
    """Метод Петрика: все минимальные докрытия оставшихся столбцов.

    Каждый столбец даёт скобку «ИЛИ простых, которые его держат». Скобки
    перемножаются distributively; после каждой скобки применяется абсорбция,
    поэтому мусор не накапливается.
    """
    combinations = [frozenset()]
    for point in remaining:
        clause = [cube for cube, covered in chart if point in covered]
        expanded = [term | {cube} for term in combinations for cube in clause]
        combinations = _absorb(expanded)
    return combinations


def cover_cost(cover) -> tuple[int, int]:
    """Классическая метрика покрытия: число кубов, затем суммарные литералы."""
    return len(cover), sum(popcount(keep) for keep, _ in cover)


def minimize_function(on_points, off_points, m: int, cap: int = 6):
    """Все покрытия минимальной стоимости для одной выходной функции."""
    if not on_points:
        return [[]]
    universe = set(range(1 << m))
    dont_care = universe - set(on_points) - set(off_points)
    full = (1 << m) - 1
    # Don't care участвуют в слияниях (дают кубам расти), но не станут
    # столбцами таблицы: проверять их покрытие не нужно.
    minterms = [(full, y) for y in set(on_points) | dont_care]

    chart = build_chart(find_primes(minterms), on_points, m)
    essential, remaining = select_essential(chart, on_points)
    variants = petrick(chart, remaining) if remaining else [frozenset()]

    covers = [sorted(essential | variant) for variant in variants]
    covers.sort(key=cover_cost)
    best = cover_cost(covers[0])
    return [cover for cover in covers if cover_cost(cover) == best][:cap]


# --------------------------------------------------------- сборка схемы


def build_circuit(covers, m: int) -> dict:
    """Двухуровневая схема из готовых покрытий всех выходов.

    Сборка идёт в один общий Circuit, поэтому НЕ и поддеревья, общие для
    разных выходов, строятся один раз.
    """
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
                    literal = circuit.gate("НЕ", literal)
                term = literal if term is None else circuit.gate("И", term, literal)
            output = term if output is None else circuit.gate("ИЛИ", output, term)
        terms.append(per_output)
        circuit.outputs.append(output if output is not None else zero_const(circuit))
    return {"circuit": circuit, "terms": terms}


def algo_qm(inverse: dict[int, int], n: int, m: int, opts: dict) -> dict:
    """Обратная схема классическим Куайном–Маккласки по каждому выходу.

    Покрытия разных выходов независимы, но схема общая, поэтому пробуем
    комбинации покрытий и берём дешёвейшую по модели стоимости. Комбинаций
    может быть много, поэтому перебор детерминированно обрезается до 24.
    """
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
        combos = combos[:: len(combos) // 24][:24]
    return pick_best([build_circuit(combo, m) for combo in combos], model)
