"""Конфигурация: границы, эталоны, пресеты."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .core.constants import N_MIN, N_MAX, M_MIN, M_MAX, EXACT_MAX_ROWS, STATE_CAP


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = str(BASE_DIR / "inversio.db")

COST_MODELS = {
    "gates": "все элементы (И + ИЛИ + НЕ)",
    "binary": "только бинарные (НЕ бесплатны)",
    "transistors": "транзисторы (НЕ 2, И/ИЛИ 6)",
}


@dataclass
class BenchmarkReference:
    """Эталонные средние для сверки перебора."""

    total: int
    dnf_no_simplify: float
    dnf_right_to_left: float
    dnf_left_to_right: float
    dnf_best_global: float | None = None
    dnf_best_per_output: float | None = None
    qm: float | None = None
    exact: float | None = None


BENCH_REF: dict[str, BenchmarkReference] = {
    "2-2": BenchmarkReference(
        total=24,
        dnf_no_simplify=7.00,
        dnf_right_to_left=3.67,
        dnf_left_to_right=3.67,
        exact=3.33,
    ),
    "2-3": BenchmarkReference(
        total=1680,
        dnf_no_simplify=10.36,
        dnf_right_to_left=4.07,
        dnf_left_to_right=4.07,
        dnf_best_global=3.69,
        dnf_best_per_output=3.47,
        qm=3.48,
        exact=3.03,
    ),
    "3-3": BenchmarkReference(
        total=40320,
        dnf_no_simplify=23.00,
        dnf_right_to_left=15.27,
        dnf_left_to_right=15.36,
    ),
}

BENCH_LABELS = [
    ("dnf_no_simplify", "СДНФ без упрощения"),
    ("dnf_right_to_left", "ДНФ, порядок →"),
    ("dnf_left_to_right", "ДНФ, порядок ←"),
    ("dnf_best_global", "ДНФ, глобальный выбор"),
    ("dnf_best_per_output", "ДНФ, порядок по выходам"),
    ("qm", "Куайн–Маккласки"),
    ("exact", "Точный синтез"),
]


PRESETS = [
    {
        "key": "parity",
        "name": "Бит чётности",
        "n": 2,
        "m": 3,
        "map": [0, 3, 6, 5],
    },
    {
        "key": "report",
        "name": "Пример отчёта",
        "n": 2,
        "m": 2,
        "map": [1, 3, 2, 0],
    },
    {
        "key": "collision",
        "name": "Коллизия И/ИЛИ",
        "n": 2,
        "m": 2,
        "map": [0, 1, 1, 3],
    },
    {
        "key": "toffoli",
        "name": "Тоффоли",
        "n": 3,
        "m": 3,
        "map": [0, 1, 2, 3, 4, 5, 7, 6],
    },
    {
        "key": "affine",
        "name": "Общий XOR",
        "n": 3,
        "m": 3,
        "map": [0, 6, 3, 5, 1, 7, 2, 4],
    },
    {
        "key": "swap",
        "name": "Обмен входов",
        "n": 2,
        "m": 2,
        "map": [0, 2, 1, 3],
    },
]
