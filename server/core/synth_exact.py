"""Алгоритм 3: точный многоуровневый синтез.

Состояние — множество доступных столбцов-сигналов на достижимых строках.
Переход — один вентиль (НЕ/И/ИЛИ). BFS при единичных весах,
ведёрная очередь Дейкстры при весах (2, 6).

Первое извлечение цели минимально: веса неотрицательны,
очередь упорядочена по стоимости, дедупликация по множеству безопасна.
"""

from __future__ import annotations

from itertools import combinations, permutations
from functools import lru_cache

from .boolean import columns_of
from .circuit import Circuit
from .constants import (
    COST_WEIGHTS,
    EXACT_MAX_ROWS,
    STATE_CAP,
    GateOp,
    INPUT_PREFIX,
)


def _circuit_from_path(path, inputs, targets, m, ones) -> Circuit | None:
    """Восстановить нетлист из пути поиска.

    Если сигнал оказался дополнением уже названного, материализуется НЕ.
    """
    circuit = Circuit(m)
    names: dict[int, str] = {}

    for i, signal in enumerate(inputs, 1):
        names[signal] = f"{INPUT_PREFIX}{i}"

    def name_of(signal: int):
        if signal in names:
            return names[signal]
        complement = ones ^ signal
        if complement in names:
            gate = circuit.gate(GateOp.NOT, names[complement])
            names[signal] = gate
            return gate
        return None

    for result, op, a, b in path:
        na = name_of(a)
        nb = None if b is None else name_of(b)
        if na is None or (b is not None and nb is None):
            return None
        names[result] = circuit.gate(op, na, nb)

    outputs = [name_of(t) for t in targets]
    if any(o is None for o in outputs):
        return None

    circuit.outputs = outputs
    return circuit


def search_exact(
    inverse: dict[int, int],
    n: int,
    m: int,
    model: str = "gates",
    limit: int = 6,
    build: bool = True,
) -> dict:
    """BFS/Дейкстра по множествам сигналов."""
    k = len(inverse)
    if k > EXACT_MAX_ROWS:
        return {"status": "unsupported"}

    w_not, w_bin = COST_WEIGHTS.get(model, (1, 1))
    inputs = columns_of(list(inverse.keys()), m)
    targets = columns_of(list(inverse.values()), n)
    ones = (1 << k) - 1

    def close(signals):
        base = frozenset(signals)
        # При бесплатных НЕ замыкаем множество дополнениями сразу
        return base | {ones ^ v for v in base} if w_not == 0 else base

    start = close(set(inputs))
    max_cost = limit * max(w_not, w_bin)

    buckets: list[list] = [[] for _ in range(max_cost + 1)]
    buckets[0].append((start, ()))
    seen = {start}
    cost, states = 0, 1

    while cost <= max_cost:
        bucket = buckets[cost]
        if not bucket:
            cost += 1
            continue

        signals, path = bucket.pop()

        if all(t in signals for t in targets):
            result = {
                "status": "ok",
                "cost": cost,
                "length": len(path),
                "states": states,
            }
            if build:
                circuit = _circuit_from_path(path, inputs, targets, m, ones)
                if circuit is None:
                    return {"status": "error", "states": states}
                result["circuit"] = circuit
            return result

        if len(path) >= limit:
            continue

        ordered = sorted(signals)
        moves = [(ones ^ a, GateOp.NOT, a, None, w_not) for a in ordered]

        for a, b in combinations(ordered, 2):
            moves.append((a & b, GateOp.AND, a, b, w_bin))
            moves.append((a | b, GateOp.OR, a, b, w_bin))

        for value, op, a, b, weight in moves:
            if value in signals:
                continue

            new_signals = close(signals | {value})
            if new_signals in seen:
                continue

            seen.add(new_signals)
            states += 1
            new_cost = cost + weight

            if new_cost <= max_cost:
                buckets[new_cost].append((new_signals, path + ((value, op, a, b),)))

            if states > STATE_CAP:
                return {"status": "capped", "states": states}

    return {"status": "limit", "states": states}


@lru_cache(maxsize=8)
def _perms(k: int):
    return tuple(permutations(range(k)))


def _permute_column(column: int, perm, k: int) -> int:
    out = 0
    for new_pos, old_pos in enumerate(perm):
        if (column >> (k - 1 - old_pos)) & 1:
            out |= 1 << (k - 1 - new_pos)
    return out


def _canon_key(inputs, targets, k: int) -> str:
    """Канонический ключ для кэша: минимум по всем перестановкам строк."""
    best = None
    for perm in _perms(k):
        a = ",".join(
            str(v) for v in sorted(_permute_column(c, perm, k) for c in inputs)
        )
        b = ",".join(
            str(v) for v in sorted(_permute_column(c, perm, k) for c in targets)
        )
        key = a + "|" + b
        if best is None or key < best:
            best = key
    return best


_EXACT_CACHE: dict[str, int | None] = {}


def exact_cached(inverse: dict[int, int], n: int, m: int, limit: int = 8) -> int | None:
    """Кэшированная стоимость точного синтеза."""
    k = len(inverse)
    if k > EXACT_MAX_ROWS:
        return None

    key = f"{limit}|" + _canon_key(
        columns_of(list(inverse.keys()), m),
        columns_of(list(inverse.values()), n),
        k,
    )

    if key in _EXACT_CACHE:
        return _EXACT_CACHE[key]

    result = search_exact(inverse, n, m, "gates", limit, build=False)
    value = result["length"] if result["status"] == "ok" else None
    _EXACT_CACHE[key] = value
    return value
