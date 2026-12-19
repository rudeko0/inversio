"""Схема из базиса {И, ИЛИ, НЕ} со структурным хешированием общих узлов."""

from __future__ import annotations

from .boolean import bits, pack
from .constants import (
    COST_WEIGHTS,
    TRANSISTOR_COST,
    GateOp,
    INPUT_PREFIX,
)


class Circuit:
    """Схема, в которой каждый элемент создаётся через gate().

    Общие узлы: gate() возвращает имя существующего элемента
    при тех же операции и входах. Провода и разветвления бесплатны.
    """

    def __init__(self, m: int):
        self.m = m
        self.gates: dict[tuple[GateOp, str, str | None], str] = {}
        self.outputs: list[str] = []

    def gate(self, op: GateOp, a: str, b: str | None = None) -> str:
        if op.is_binary and b is not None and b < a:
            a, b = b, a  # коммутативность И и ИЛИ
        key = (op, a, b)
        if key not in self.gates:
            self.gates[key] = f"t{len(self.gates) + 1}"
        return self.gates[key]

    def values(self, y: int) -> dict[str, int]:
        """Вычислить все сигналы схемы на входном слове y."""
        vals = {f"{INPUT_PREFIX}{i}": v for i, v in enumerate(bits(y, self.m), 1)}
        for (op, a, b), name in self.gates.items():
            if op == GateOp.NOT:
                vals[name] = 1 - vals[a]
            elif op == GateOp.AND:
                vals[name] = vals[a] & vals[b]
            elif op == GateOp.OR:
                vals[name] = vals[a] | vals[b]
        return vals

    def evaluate(self, y: int) -> int:
        """Выходное слово схемы на входе y."""
        vals = self.values(y)
        return pack(vals[name] for name in self.outputs)

    def depth_map(self) -> dict[str, int]:
        """Глубина каждого сигнала в схеме."""
        depth = {f"{INPUT_PREFIX}{i}": 0 for i in range(1, self.m + 1)}
        for (op, a, b), name in self.gates.items():
            if op.is_unary:
                depth[name] = depth.get(a, 0) + 1
            else:
                depth[name] = max(depth.get(a, 0), depth.get(b, 0)) + 1
        return depth

    def metrics(self) -> dict[str, int]:
        """Метрики схемы для всех трёх моделей стоимости."""
        depth = self.depth_map()
        binary = sum(1 for (op, _, _) in self.gates if op.is_binary)
        nots = sum(1 for (op, _, _) in self.gates if op.is_unary)
        return {
            "gates": len(self.gates),
            "binary": binary,
            "nots": nots,
            "depth": max((depth.get(o, 0) for o in self.outputs), default=0),
            "transistors": sum(TRANSISTOR_COST[op] for op, _, _ in self.gates),
        }

    def netlist(self) -> list[dict]:
        """Список элементов для JSON-сериализации."""
        return [
            {
                "name": name,
                "op": op.value,
                "in": [a] if b is None else [a, b],
            }
            for (op, a, b), name in self.gates.items()
        ]

    def show(self) -> None:
        """Человекочитаемый вывод для отладки."""
        for (op, a, b), name in self.gates.items():
            expr = f"{op.value} {a}" if op.is_unary else f"{a} {op.value} {b}"
            print(f"{name} = {expr}")
        for i, name in enumerate(self.outputs, 1):
            print(f"x{i} = {name}")


def cost_of(metrics: dict, model: str = "gates") -> int:
    """Выбор стоимости по модели: gates / binary / transistors."""
    if model == "binary":
        return metrics["binary"]
    if model == "transistors":
        return metrics["transistors"]
    return metrics["gates"]


def zero_const(circuit: Circuit) -> str:
    """Константа 0 в базисе без свободных констант: y1 ∧ ¬y1."""
    inv = circuit.gate(GateOp.NOT, f"{INPUT_PREFIX}1")
    return circuit.gate(GateOp.AND, f"{INPUT_PREFIX}1", inv)
