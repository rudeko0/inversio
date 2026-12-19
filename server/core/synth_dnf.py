"""Алгоритм 1: жадная двухуровневая эвристика.

Без orders — СДНФ по достижимым единицам с общими узлами.
С orders — раздувание минтермов до простых импликант
в заданном порядке переменных.
"""

from __future__ import annotations

from .circuit import Circuit, cost_of, zero_const
from .constants import GateOp


def _collect_positives(
    inverse: dict[int, int], n: int, i: int
) -> tuple[list[int], list[int]]:
    """Разделить достижимые Y на positive (bit i = 1) и negative (bit i = 0)."""
    bit = 1 << (n - 1 - i)
    positive = [y for y, x in inverse.items() if x & bit]
    negative = [y for y, x in inverse.items() if not x & bit]
    return positive, negative


def _expand_term(
    y: int, off: list[int], m: int, order: list[int] | None
) -> tuple[int, int]:
    """Раздуть минтерм y до простой импликанты, не задевая off.

    Если order=None, раздувания не происходит (остаётся минтерм).
    """
    mask = (1 << m) - 1
    if order is None:
        return mask, y & mask

    for j in order:
        smaller = mask ^ (1 << j)
        # Проверяем: не накроет ли уменьшенный куб ни одного запрета?
        if all((z & smaller) != (y & smaller) for z in off):
            mask = smaller
    return mask, y & mask


def _is_covered(y: int, terms: list[tuple[int, int]]) -> bool:
    """Покрыта ли точка y уже построенными кубами."""
    return any((y & mask) == pat for mask, pat in terms)


def _build_output(circuit: Circuit, terms: list[tuple[int, int]], m: int) -> str:
    """Собрать ИЛИ-конъюнкций в один выход схемы."""
    output = None
    for mask, pattern in terms:
        term = None
        for j in range(m):
            flag = 1 << (m - 1 - j)
            if mask & flag:
                literal = f"y{j + 1}"
                if not pattern & flag:
                    literal = circuit.gate(GateOp.NOT, literal)
                term = (
                    literal if term is None else circuit.gate(GateOp.AND, term, literal)
                )
        output = term if output is None else circuit.gate(GateOp.OR, output, term)
    return output if output is not None else zero_const(circuit)


def build_dnf(
    inverse: dict[int, int], n: int, m: int, orders=None, use_dc: bool = True
) -> dict:
    """Основная функция: ДНФ с опциональным раздуванием кубов.

    orders — список порядков удаления переменных, по одному на выход.
    use_dc=False превращает безразличные наборы в запреты.
    """
    circuit = Circuit(m)
    all_terms = []
    universe = range(1 << m)

    for i in range(n):
        positive, negative = _collect_positives(inverse, n, i)
        positive_set = set(positive)

        # Множество запретов: достижимые нули (или всё незаполненное, если dc выключены)
        off = negative if use_dc else [y for y in universe if y not in positive_set]

        order = orders[i] if orders is not None else None
        terms: list[tuple[int, int]] = []

        for y in positive:
            if order is not None and _is_covered(y, terms):
                continue  # эта единица уже покрыта предыдущим кубом
            mask, pattern = _expand_term(y, off, m, order)
            terms.append((mask, pattern))

        all_terms.append([{"mask": mk, "pat": pt} for mk, pt in terms])
        circuit.outputs.append(_build_output(circuit, terms, m))

    return {"circuit": circuit, "terms": all_terms}


def pick_best(candidates: list[dict], model: str = "gates") -> dict:
    """Выбрать кандидата с минимальной стоимостью."""
    best, best_cost = None, None
    for cand in candidates:
        value = cost_of(cand["circuit"].metrics(), model)
        if best_cost is None or value < best_cost:
            best, best_cost = cand, value
    return best


def algo_dnf(inverse: dict[int, int], n: int, m: int, opts: dict) -> dict:
    """Перебор вариантов ДНФ и выбор лучшего.

    При per_output=True пробуем 2^n комбинаций порядков (независимый на каждый выход).
    Это чинит пропуск 82 из 90 проводных схем в переборе 2→3.
    """
    use_dc = opts.get("use_dc", True)
    per_output = opts.get("per_output", True)
    model = opts.get("model", "gates")

    right, left = list(range(m)), list(range(m - 1, -1, -1))
    candidates = [build_dnf(inverse, n, m, None, use_dc)]

    if per_output:
        for mask in range(1 << n):
            orders = [left if (mask >> i) & 1 else right for i in range(n)]
            candidates.append(build_dnf(inverse, n, m, orders, use_dc))
    else:
        candidates.append(build_dnf(inverse, n, m, [right] * n, use_dc))
        candidates.append(build_dnf(inverse, n, m, [left] * n, use_dc))

    return pick_best(candidates, model)
