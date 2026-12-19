"""Константы проекта. Все магические числа живут здесь."""

from __future__ import annotations

from enum import Enum


class GateOp(str, Enum):
    """Операции базиса. Значения — латинские строки,
    которые попадают в JSON-нетлист и используются как ключи структурного хеша."""

    NOT = "NOT"
    AND = "AND"
    OR = "OR"

    @property
    def is_binary(self) -> bool:
        return self in (GateOp.AND, GateOp.OR)

    @property
    def is_unary(self) -> bool:
        return self == GateOp.NOT


N_MIN, N_MAX = 1, 3
M_MIN, M_MAX = 1, 4

EXACT_MAX_ROWS = 4
STATE_CAP = 120_000

COST_WEIGHTS: dict[str, tuple[int, int]] = {
    "gates": (1, 1),
    "binary": (0, 1),
    "transistors": (2, 6),
}

TRANSISTOR_COST = {
    GateOp.NOT: 2,
    GateOp.AND: 6,
    GateOp.OR: 6,
}

INPUT_PREFIX = "y"
