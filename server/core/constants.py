from __future__ import annotations

from enum import Enum


class GateOp(str, Enum):
    NOT = "НЕ"
    AND = "И"
    OR = "ИЛИ"

    @property
    def is_binary(self) -> bool:
        return self in (GateOp.AND, GateOp.OR)

    @property
    def is_unary(self) -> bool:
        return self == GateOp.NOT


# Границы размерностей
N_MIN, N_MAX = 1, 3
M_MIN, M_MAX = 1, 4

# Ограничения точного поиска
EXACT_MAX_ROWS = 4  # 2^n <= 4: при n=3 пространство состояний 2^256
STATE_CAP = 120_000  # потолок числа просмотренных состояний

# Модели стоимости: (вес_НЕ, вес_бинарного)
COST_WEIGHTS: dict[str, tuple[int, int]] = {
    "gates": (1, 1),
    "binary": (0, 1),  # НЕ бесплатны
    "transistors": (2, 6),  # КМОП: НЕ=2 транзистора, И/ИЛИ=6
}

# Транзисторная стоимость по типам элементов
TRANSISTOR_COST = {
    GateOp.NOT: 2,
    GateOp.AND: 6,
    GateOp.OR: 6,
}

# Префикс имён входных сигналов
INPUT_PREFIX = "y"
