"""Юнит-тесты ядра."""

import itertools
import pytest

from server.core.boolean import (
    mobius,
    anf_eval,
    bits,
    pack,
    funcs_from_map,
    identity_anf,
    columns_of,
)
from server.core.inverse import build_inverse, affine_info, verify_independent
from server.core.synth_dnf import build_dnf, algo_dnf, pick_best
from server.core.synth_qm import algo_qm, try_merge, find_primes, minimize_function
from server.core.synth_exact import search_exact, exact_cached

# Эталонные значения из полного перебора
CASE_2_2_TOTAL = 24
CASE_2_2_EXACT_SUM = 80
CASE_2_2_DISTRIBUTION = {0: 2, 1: 4, 2: 2, 4: 8, 5: 8}
CASE_2_2_BINARY_SUM = 48
CASE_2_3_TOTAL = 1680
CASE_2_3_EXACT_SUM = 5088

PARITY = {0: 0, 3: 1, 6: 2, 5: 3}
REPORT = {1: 0, 3: 1, 2: 2, 0: 3}


def test_bits_pack_roundtrip():
    for width in (1, 2, 3, 4):
        for value in range(1 << width):
            assert pack(bits(value, width)) == value


def test_mobius_is_involution():
    for vector in itertools.product((0, 1), repeat=4):
        assert mobius(mobius(list(vector), 2), 2) == list(vector)


def test_anf_eval_matches_mobius_table():
    for coeff in itertools.product((0, 1), repeat=4):
        table = mobius(list(coeff), 2)
        for x in range(4):
            assert anf_eval(coeff, x) == table[x]


def test_collision_detected_for_and_or():
    functions = funcs_from_map([0, 1, 1, 3], 2, 2)
    inv = build_inverse(functions, 2)
    assert not inv.ok and inv.reason == "collision"
    assert {inv.collisions[0].a, inv.collisions[0].b} == {1, 2}


def test_n_greater_than_m_rejected():
    inv = build_inverse([[0, 1, 1, 0]], 2)
    assert not inv.ok and inv.reason == "n>m"


def test_identity_anf_is_injective():
    for n in (1, 2, 3):
        for m in range(n, 5):
            assert build_inverse(identity_anf(n, m), n).ok


def test_parity_global_order_costs_five():
    right, left = [0, 1, 2], [2, 1, 0]
    candidates = [
        build_dnf(PARITY, 2, 3, None, True),
        build_dnf(PARITY, 2, 3, [right] * 2, True),
        build_dnf(PARITY, 2, 3, [left] * 2, True),
    ]
    assert len(pick_best(candidates, "gates")["circuit"].gates) == 5


def test_parity_per_output_order_costs_zero():
    result = algo_dnf(
        PARITY, 2, 3, {"use_dc": True, "per_output": True, "model": "gates"}
    )
    assert len(result["circuit"].gates) == 0
    assert result["circuit"].outputs == ["y1", "y3"]


def test_parity_qm_costs_zero():
    result = algo_qm(PARITY, 2, 3, {"use_dc": True, "model": "gates"})
    assert len(result["circuit"].gates) == 0


def test_try_merge():
    assert try_merge((7, 6), (7, 7)) == (6, 6)
    assert try_merge((7, 6), (7, 4)) == (5, 4)
    assert try_merge((7, 6), (7, 5)) is None
    assert try_merge((7, 6), (3, 2)) is None


def test_parity_first_output_is_single_prime():
    covers = minimize_function((6, 5), (0, 3), 3)
    assert covers == [[(4, 4)]]


def test_qm_primes_for_parity_second_output():
    covers = minimize_function((3, 5), (0, 6), 3)
    assert covers == [[(1, 1)]]


def test_report_example_exact_minimum_is_five():
    result = search_exact(REPORT, 2, 2, "gates", 8, True)
    assert result["status"] == "ok" and len(result["circuit"].gates) == 5


def test_all_three_algorithms_verify_on_parity():
    functions = funcs_from_map([0, 3, 6, 5], 2, 3)
    circuits = [
        algo_dnf(PARITY, 2, 3, {"use_dc": True, "per_output": True, "model": "gates"})[
            "circuit"
        ],
        algo_qm(PARITY, 2, 3, {"use_dc": True, "model": "gates"})["circuit"],
        search_exact(PARITY, 2, 3, "gates", 6, True)["circuit"],
    ]
    for circuit in circuits:
        check = verify_independent(functions, 2, circuit)
        assert check["pass"] == check["total"] == 4


def test_affine_detection_and_rank():
    assert affine_info(funcs_from_map([0, 3, 6, 5], 2, 3), 2) == {
        "aff": True,
        "rank": 2,
    }
    assert (
        affine_info(funcs_from_map([0, 1, 2, 3, 4, 5, 7, 6], 3, 3), 3)["aff"] is False
    )


def test_exact_unsupported_for_three_inputs():
    inverse = {x: x for x in range(8)}
    assert search_exact(inverse, 3, 3)["status"] == "unsupported"


def test_enumeration_2_to_2_total_and_distribution():
    total, distribution = 0, {}
    for perm in itertools.permutations(range(4)):
        inverse = {perm[x]: x for x in range(4)}
        result = search_exact(inverse, 2, 2, "gates", 8, False)
        assert result["status"] == "ok"
        total += result["length"]
        distribution[result["length"]] = distribution.get(result["length"], 0) + 1
    assert total == CASE_2_2_EXACT_SUM
    assert distribution == CASE_2_2_DISTRIBUTION


def test_enumeration_2_to_2_free_inverters():
    total = 0
    for perm in itertools.permutations(range(4)):
        inverse = {perm[x]: x for x in range(4)}
        total += search_exact(inverse, 2, 2, "binary", 8, False)["cost"]
    assert total == CASE_2_2_BINARY_SUM


@pytest.mark.slow
def test_enumeration_2_to_3_exact_total():
    total = sum(
        exact_cached({perm[x]: x for x in range(4)}, 2, 3, 8)
        for perm in itertools.permutations(range(8), 4)
    )
    assert total == CASE_2_3_EXACT_SUM


def test_columns_of_matches_manual():
    assert columns_of([0b00, 0b11, 0b10], 2) == [0b011, 0b010]


def test_exact_search_marks_scope_as_depth_limited():
    result = search_exact({0: 0, 1: 1, 2: 2, 3: 3}, 2, 2, "gates", 1, False)
    assert result["status"] == "ok"
    assert result["optimal_within_limit"] is True
    assert result["cost"] == 0
    assert result["length"] == 0
