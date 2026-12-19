"""Точный синтез обратной схемы поиском по множествам сигналов.

Поиск минимизирует выбранную стоимость при ограничении на число
добавляемых элементов (limit). Для каждого множества сигналов хранится
недоминируемая граница по паре (стоимость, число элементов): это важно,
поскольку минимальная по стоимости последовательность не всегда самая
короткая, а ограничение limit относится именно к длине последовательности.
"""

from __future__ import annotations

from functools import lru_cache
from heapq import heappop, heappush
from itertools import combinations, count, permutations

from .boolean import columns_of
from .circuit import Circuit
from .constants import COST_WEIGHTS, EXACT_MAX_ROWS, STATE_CAP, GateOp, INPUT_PREFIX


def _circuit_from_path(path, inputs, targets, m: int, ones: int) -> Circuit | None:
    """Восстановить нетлист из найденной последовательности элементов."""
    circuit = Circuit(m)
    names: dict[int, str] = {}

    for index, signal in enumerate(inputs, 1):
        names[signal] = f"{INPUT_PREFIX}{index}"

    def name_of(signal: int) -> str | None:
        if signal in names:
            return names[signal]

        complement = ones ^ signal
        if complement in names:
            gate = circuit.gate(GateOp.NOT, names[complement])
            names[signal] = gate
            return gate

        return None

    for result, op, first, second in path:
        first_name = name_of(first)
        second_name = None if second is None else name_of(second)
        if first_name is None or (second is not None and second_name is None):
            return None

        names[result] = circuit.gate(op, first_name, second_name)

    outputs = [name_of(target) for target in targets]
    if any(output is None for output in outputs):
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
    """Найти минимальную по стоимости схему глубины не более ``limit``.

    Алгоритм Дейкстры работает по множествам доступных сигналов. Для одного
    состояния сохраняются все недоминируемые пары (стоимость, длина пути),
    чтобы более короткий путь не был потерян из-за более дешёвого, но длинного.
    """
    if limit < 0:
        raise ValueError("Ограничение числа элементов не может быть отрицательным.")
    if not inverse:
        return {"status": "error", "states": 0}

    row_count = len(inverse)
    if row_count > EXACT_MAX_ROWS:
        return {"status": "unsupported", "states": 0}

    not_weight, binary_weight = COST_WEIGHTS.get(model, COST_WEIGHTS["gates"])
    inputs = columns_of(list(inverse.keys()), m)
    targets = columns_of(list(inverse.values()), n)
    all_ones = (1 << row_count) - 1

    def close_complements(signals):
        """Добавить дополнения бесплатно, если инверторы бесплатны."""
        base = frozenset(signals)
        if not_weight == 0:
            return base | frozenset(all_ones ^ signal for signal in base)
        return base

    start = close_complements(inputs)
    max_cost = limit * max(not_weight, binary_weight)

    # В frontier хранятся недоминируемые пары (cost, depth) для каждого state.
    frontier: dict[frozenset[int], set[tuple[int, int]]] = {start: {(0, 0)}}
    sequence = count()
    queue = [(0, 0, next(sequence), start, ())]
    states = 1

    while queue:
        cost, depth, _, signals, path = heappop(queue)

        # Удалённая доминируемая метка могла остаться в очереди.
        if (cost, depth) not in frontier.get(signals, set()):
            continue

        if all(target in signals for target in targets):
            result = {
                "status": "ok",
                "cost": cost,
                "length": depth,
                "states": states,
                "optimal_within_limit": True,
            }
            if build:
                circuit = _circuit_from_path(
                    path, inputs, targets, m, all_ones
                )
                if circuit is None:
                    return {"status": "error", "states": states}
                result["circuit"] = circuit
            return result

        if depth >= limit:
            continue

        ordered = sorted(signals)
        moves = [
            (all_ones ^ signal, GateOp.NOT, signal, None, not_weight)
            for signal in ordered
        ]

        for first, second in combinations(ordered, 2):
            moves.append((first & second, GateOp.AND, first, second, binary_weight))
            moves.append((first | second, GateOp.OR, first, second, binary_weight))

        for value, op, first, second, weight in moves:
            if value in signals:
                continue

            new_cost = cost + weight
            new_depth = depth + 1
            if new_cost > max_cost:
                continue

            new_signals = close_complements(signals | {value})
            labels = frontier.setdefault(new_signals, set())

            # Уже найденная метка не хуже по стоимости и длине.
            if any(
                old_cost <= new_cost and old_depth <= new_depth
                for old_cost, old_depth in labels
            ):
                continue

            # Новая метка вытесняет все метки, которые она доминирует.
            labels.difference_update(
                {
                    (old_cost, old_depth)
                    for old_cost, old_depth in labels
                    if new_cost <= old_cost and new_depth <= old_depth
                }
            )
            labels.add((new_cost, new_depth))

            new_path = path + ((value, op, first, second),)
            heappush(
                queue,
                (new_cost, new_depth, next(sequence), new_signals, new_path),
            )
            states += 1

            if states > STATE_CAP:
                return {"status": "capped", "states": states}

    return {"status": "limit", "states": states}


@lru_cache(maxsize=8)
def _perms(row_count: int):
    return tuple(permutations(range(row_count)))


def _permute_column(column: int, perm, row_count: int) -> int:
    result = 0
    for new_pos, old_pos in enumerate(perm):
        if (column >> (row_count - 1 - old_pos)) & 1:
            result |= 1 << (row_count - 1 - new_pos)
    return result


def _canon_key(inputs, targets, row_count: int) -> str:
    """Канонический ключ с учётом перестановок строк таблицы истинности."""
    best = None
    for perm in _perms(row_count):
        input_key = ",".join(
            str(value)
            for value in sorted(
                _permute_column(column, perm, row_count) for column in inputs
            )
        )
        target_key = ",".join(
            str(value)
            for value in sorted(
                _permute_column(column, perm, row_count) for column in targets
            )
        )
        key = input_key + "|" + target_key
        if best is None or key < best:
            best = key
    return best or ""


_EXACT_CACHE: dict[str, int | None] = {}


def exact_cached(
    inverse: dict[int, int], n: int, m: int, limit: int = 8
) -> int | None:
    """Вернуть кэшированную минимальную стоимость в рамках заданного лимита."""
    row_count = len(inverse)
    if row_count > EXACT_MAX_ROWS:
        return None

    key = f"{limit}|" + _canon_key(
        columns_of(list(inverse.keys()), m),
        columns_of(list(inverse.values()), n),
        row_count,
    )

    if key not in _EXACT_CACHE:
        result = search_exact(inverse, n, m, "gates", limit, build=False)
        _EXACT_CACHE[key] = (
            result["cost"] if result["status"] == "ok" else None
        )

    return _EXACT_CACHE[key]
