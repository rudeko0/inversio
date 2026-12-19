# server/core/circuit.py
"""Схема из И / ИЛИ / НЕ с переиспользованием общих узлов и тремя моделями стоимости."""

from __future__ import annotations
from .boolean import bits, pack

COST_MODELS = ("gates", "binary", "transistors")
# Транзисторная модель: НЕ — 2, И и ИЛИ — 6 (КМОП, NAND/NOR + инвертор).
TRANSISTORS = {"НЕ": 2, "И": 6, "ИЛИ": 6}


class Circuit:
    def __init__(self, m: int):
        self.m = m
        self.gates: dict[tuple, str] = {}
        self.outputs: list[str] = []

    def gate(self, op: str, a: str, b: str | None = None) -> str:
        if b is not None and b < a:
            a, b = b, a
        key = (op, a, b)
        if key not in self.gates:
            self.gates[key] = f"t{len(self.gates) + 1}"
        return self.gates[key]

    def values(self, y: int) -> dict[str, int]:
        vals = {f"y{i}": v for i, v in enumerate(bits(y, self.m), 1)}
        for (op, a, b), name in self.gates.items():
            if op == "НЕ":
                vals[name] = 1 - vals[a]
            elif op == "И":
                vals[name] = vals[a] & vals[b]
            elif op == "ИЛИ":
                vals[name] = vals[a] | vals[b]
            else:
                raise ValueError(f"Неизвестный элемент: {op}")
        return vals

    def evaluate(self, y: int) -> int:
        vals = self.values(y)
        return pack(vals[name] for name in self.outputs)

    def depth_map(self) -> dict[str, int]:
        depth = {f"y{i}": 0 for i in range(1, self.m + 1)}
        for (op, a, b), name in self.gates.items():
            if b is None:
                depth[name] = depth.get(a, 0) + 1
            else:
                depth[name] = max(depth.get(a, 0), depth.get(b, 0)) + 1
        return depth

    def metrics(self) -> dict[str, int]:
        depth = self.depth_map()
        binary = sum(1 for (op, _, _) in self.gates if op != "НЕ")
        nots = len(self.gates) - binary
        return {
            "gates": len(self.gates),
            "binary": binary,
            "nots": nots,
            "depth": max((depth.get(o, 0) for o in self.outputs), default=0),
            "transistors": 6 * binary + 2 * nots,
        }

    def netlist(self) -> list[dict]:
        return [
            {"name": name, "op": op, "in": [a] if b is None else [a, b]}
            for (op, a, b), name in self.gates.items()
        ]

    def show(self) -> None:
        for (op, a, b), name in self.gates.items():
            print(f"{name} = " + (f"НЕ {a}" if b is None else f"{a} {op} {b}"))
        for i, name in enumerate(self.outputs, 1):
            print(f"x{i} = {name}")


def cost_of(metrics: dict, model: str = "gates") -> int:
    if model == "binary":
        return metrics["binary"]
    if model == "transistors":
        return metrics["transistors"]
    return metrics["gates"]


def zero_const(circuit: Circuit) -> str:
    """Константа 0 в базисе без свободных констант: y1 И НЕ y1."""
    inv = circuit.gate("НЕ", "y1")
    return circuit.gate("И", "y1", inv)
