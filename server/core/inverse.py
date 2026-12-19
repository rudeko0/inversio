"""Обратимость схемы, аффинная классификация, независимая верификация."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .boolean import mobius, pack, anf_eval, popcount
from .circuit import Circuit


@dataclass(frozen=True)
class Collision:
    y: int
    a: int
    b: int


@dataclass
class Inverse:
    ok: bool
    map: dict[int, int]
    collisions: list[Collision] = field(default_factory=list)
    reason: str | None = None
    n: int = 0
    m: int = 0


def build_inverse(functions: Sequence[Sequence[int]], n: int) -> Inverse:
    """Словарь {достижимый Y: X} по коэффициентам АНФ выходов."""
    m = len(functions)
    if not m:
        return Inverse(False, {}, [], "empty", n, 0)
    if n > m:
        return Inverse(False, {}, [], "n>m", n, m)

    columns = [mobius(f, n) for f in functions]
    mapping: dict[int, int] = {}
    collisions: list[Collision] = []

    for x in range(1 << n):
        y = pack(col[x] for col in columns)
        if y in mapping:
            collisions.append(Collision(y, mapping[y], x))
        else:
            mapping[y] = x

    return Inverse(
        not collisions,
        mapping,
        collisions,
        "collision" if collisions else None,
        n,
        m,
    )


def build_inverse_from_map(mapping: dict[int, int], n: int, m: int) -> Inverse:
    """Готовая инъекция (используется в переборе, где коллизий нет по построению)."""
    return Inverse(True, dict(mapping), [], None, n, m)


def affine_info(functions: Sequence[Sequence[int]], n: int) -> dict:
    """Проверка аффинности и ранг матрицы над GF(2)."""
    affine = True
    matrix = []

    for f in functions:
        for mask, c in enumerate(f):
            if c and popcount(mask) > 1:
                affine = False
        matrix.append([f[1 << (n - 1 - i)] for i in range(n)])

    if not affine:
        return {"aff": False, "rank": None}

    M = [row[:] for row in matrix]
    rank = 0
    for col in range(n):
        pivot = next((r for r in range(rank, len(M)) if M[r][col]), None)
        if pivot is None:
            continue
        M[rank], M[pivot] = M[pivot], M[rank]
        for r in range(len(M)):
            if r != rank and M[r][col]:
                M[r] = [a ^ b for a, b in zip(M[r], M[rank])]
        rank += 1

    return {"aff": True, "rank": rank}


def verify_independent(
    functions: Sequence[Sequence[int]], n: int, circuit: Circuit
) -> dict:
    """Независимая проверка G(F(X)) = X.

    F считается прямо по мономам (anf_eval), G — симуляцией вентилей.
    """
    passed, fails = 0, []
    for x in range(1 << n):
        y = pack(anf_eval(f, x) for f in functions)
        if circuit.evaluate(y) == x:
            passed += 1
        else:
            fails.append(x)
    return {"pass": passed, "total": 1 << n, "fails": fails}
