# server/core/boolean.py
"""Булевы примитивы: биты, упаковка, преобразование Мёбиуса, вычисление АНФ."""

from __future__ import annotations
from typing import Iterable, Sequence


def bits(number: int, width: int) -> list[int]:
    """Биты слева направо: старший бит соответствует первой переменной."""
    return [(number >> (width - 1 - i)) & 1 for i in range(width)]


def pack(row: Iterable[int]) -> int:
    number = 0
    for bit in row:
        number = (number << 1) | int(bit)
    return number


def binary(value: int, width: int) -> str:
    return format(value, f"0{width}b")


def popcount(x: int) -> int:
    count = 0
    while x:
        x &= x - 1
        count += 1
    return count


def check_row(row: Sequence[int], n: int) -> None:
    if n < 1:
        raise ValueError("Число входов должно быть положительным.")
    if len(row) != 2**n:
        raise ValueError(f"Ожидается 2^{n} значений, получено {len(row)}.")
    if any(v not in (0, 1) for v in row):
        raise ValueError("Допустимы только 0 и 1.")


def mobius(values: Sequence[int], n: int) -> list[int]:
    """Быстрое преобразование Мёбиуса над GF(2). Инволюция: повтор возвращает исходное."""
    check_row(values, n)
    coeff = list(values)
    for i in range(n - 1, -1, -1):
        bit = 1 << i
        for mask in range(1 << n):
            if mask & bit:
                coeff[mask] ^= coeff[mask ^ bit]
    return coeff


furie = mobius  # имя из исходной программы


def anf_eval(coeff: Sequence[int], x: int) -> int:
    """Значение полинома Жегалкина на наборе x. Моном равен 1, если mask ⊆ x."""
    result = 0
    for mask, c in enumerate(coeff):
        if c and (x & mask) == mask:
            result ^= 1
    return result


def columns_of(numbers: Sequence[int], width: int) -> list[int]:
    """Столбцы таблицы: один int, по биту на каждую строку."""
    rows = [bits(v, width) for v in numbers]
    if not rows:
        return [0] * width
    return [pack(col) for col in zip(*rows)]


def funcs_from_map(mapping: Sequence[int], n: int, m: int) -> list[list[int]]:
    """Отображение X → Y (список длины 2^n) в коэффициенты Жегалкина по выходам."""
    out = []
    for j in range(m):
        column = [(mapping[x] >> (m - 1 - j)) & 1 for x in range(1 << n)]
        out.append(mobius(column, n))
    return out


def identity_anf(n: int, m: int) -> list[list[int]]:
    """Тождественная схема Y = X при m >= n: каждый выход — одна переменная или ноль."""
    out = []
    for j in range(m):
        row = [0] * (1 << n)
        pos = m - 1 - j
        if pos < n:
            row[1 << pos] = 1
        out.append(row)
    return out
