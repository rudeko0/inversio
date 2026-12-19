"""Обратимость и аффинность: тонкая обёртка над ядром."""

from __future__ import annotations

import logging

from ..core.boolean import mobius
from ..core.inverse import build_inverse, affine_info

logger = logging.getLogger(__name__)


def analyze(n: int, m: int, anf: list[list[int]]) -> dict:
    inv = build_inverse(anf, n)
    aff = affine_info(anf, n)

    if not inv.ok:
        logger.info(
            "Схема необратима: n=%d, m=%d, reason=%s, collisions=%d",
            n,
            m,
            inv.reason,
            len(inv.collisions),
        )

    columns = [mobius(f, n) for f in anf]
    forward = []

    for x in range(1 << n):
        y = 0
        row_bits = []
        for j in range(m):
            value = columns[j][x]
            row_bits.append(value)
            y = (y << 1) | value
        forward.append({"x": f"{x:0{n}b}", "y": f"{y:0{m}b}", "bits": row_bits})

    inverse_rows = (
        [{"y": f"{y:0{m}b}", "x": f"{x:0{n}b}"} for y, x in sorted(inv.map.items())]
        if inv.ok
        else []
    )

    collisions = [
        {"y": f"{c.y:0{m}b}", "x": [f"{c.a:0{n}b}", f"{c.b:0{n}b}"]}
        for c in inv.collisions
    ]

    return {
        "injective": inv.ok,
        "reason": inv.reason,
        "collisions": collisions,
        "unreachable_count": (1 << m) - (1 << n) if inv.ok else 0,
        "affine": aff["aff"],
        "rank_gf2": aff["rank"],
        "forward_table": forward,
        "inverse_table": inverse_rows,
    }
