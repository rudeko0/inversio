"""Воспроизводит ограничение перебора покрытий в реализации Куайна—Мак-Класки.

Для заданной инъекции текущий algo_qm рассматривает не более 24 комбинаций
покрытий. Скрипт сравнивает этот результат со всеми комбинациями покрытий,
которые вернула та же minimize_function с тем же cap=6 на каждый выход.
"""

from itertools import product
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from server.core.boolean import funcs_from_map
from server.core.circuit import cost_of
from server.core.inverse import build_inverse
from server.core.synth_dnf import pick_best
from server.core.synth_qm import algo_qm, build_circuit, minimize_function


# Значения Y для X = 000, 001, ..., 111.
MAPPING = [12, 9, 8, 11, 15, 2, 5, 3]
N_INPUTS = 3
M_OUTPUTS = 4


def exhaustive_cover_search(inverse: dict[int, int]):
    """Перебрать все комбинации первых шести минимальных покрытий каждого выхода."""
    universe = list(range(1 << M_OUTPUTS))
    covers_by_output = []

    for output_index in range(N_INPUTS):
        bit = 1 << (N_INPUTS - 1 - output_index)
        on_points = [y for y, x in inverse.items() if x & bit]
        off_points = [y for y, x in inverse.items() if not x & bit]
        covers_by_output.append(
            minimize_function(on_points, off_points, M_OUTPUTS, cap=6)
        )

    combinations = list(product(*covers_by_output))
    best = pick_best(
        [build_circuit(combination, M_OUTPUTS) for combination in combinations],
        "gates",
    )
    return best, [len(covers) for covers in covers_by_output], len(combinations)


def main() -> None:
    anf = funcs_from_map(MAPPING, N_INPUTS, M_OUTPUTS)
    inverse = build_inverse(anf, N_INPUTS)
    if not inverse.ok:
        raise RuntimeError("Контрольное отображение должно быть инъективным")

    current = algo_qm(
        inverse.map,
        N_INPUTS,
        M_OUTPUTS,
        {"use_dc": True, "model": "gates"},
    )
    exhaustive, counts, total_combinations = exhaustive_cover_search(inverse.map)

    current_cost = cost_of(current["circuit"].metrics(), "gates")
    exhaustive_cost = cost_of(exhaustive["circuit"].metrics(), "gates")

    print(f"Отображение: {MAPPING}")
    print(f"Инъективно: {inverse.ok}")
    print(f"Вариантов покрытий по выходам (cap=6): {counts}")
    print(f"Всего комбинаций без отсечения до 24: {total_combinations}")
    print(f"Текущий algo_qm: {current_cost} элементов")
    print(f"Все комбинации: {exhaustive_cost} элементов")

    if current_cost <= exhaustive_cost:
        raise SystemExit(
            "Ожидаемое расхождение не воспроизвелось: проверьте версию алгоритма."
        )


if __name__ == "__main__":
    main()
