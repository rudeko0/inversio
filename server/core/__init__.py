# server/core/__init__.py
"""Чистое ядро. Не импортирует ничего из server.services, server.db, fastapi."""

from .boolean import (
    bits,
    pack,
    binary,
    popcount,
    mobius,
    furie,
    anf_eval,
    columns_of,
    funcs_from_map,
    identity_anf,
)
from .circuit import Circuit, cost_of, zero_const
from .inverse import (
    build_inverse,
    build_inverse_from_map,
    affine_info,
    verify_independent,
    Collision,
    Inverse,
)

__all__ = [
    "bits",
    "pack",
    "binary",
    "popcount",
    "mobius",
    "furie",
    "anf_eval",
    "columns_of",
    "funcs_from_map",
    "identity_anf",
    "Circuit",
    "cost_of",
    "zero_const",
    "build_inverse",
    "build_inverse_from_map",
    "affine_info",
    "verify_independent",
    "Collision",
    "Inverse",
]
