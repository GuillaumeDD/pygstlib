"""Fail-fast guards: mutation invalidation and type consistency.

Pins the behaviors introduced by backlog story 001.
"""

import random

import pytest

from pygstlib import GeneralizedSuffixTree


def test_mixed_sequence_types_rejected():
    tree = GeneralizedSuffixTree(["abc"])
    with pytest.raises(TypeError, match="single sequence type"):
        tree.add(["a", "b"])
    # after clear() a new type is fine
    tree.clear()
    tree.add(["a", "b"])
    assert tree.find(["b"]) == [(0, 1)]


def test_result_invalidated_by_clear():
    tree = GeneralizedSuffixTree(["abcde", "abcde"])
    result = tree.multiple_common_subsequence()
    tree.clear()
    with pytest.raises(RuntimeError, match="modified after"):
        list(result.subsequences(2))
    with pytest.raises(RuntimeError, match="modified after"):
        list(result)


def test_result_invalidated_by_add():
    tree = GeneralizedSuffixTree(["abcde", "abcde"])
    result = tree.multiple_common_subsequence()
    tree.add("xyz")
    with pytest.raises(RuntimeError, match="modified after"):
        list(result.subsequences(2))
    # metadata snapshots remain readable (documented behavior)
    assert result.count(2) == 5
    assert result.longest(2) == 5
    assert result.occurrences == {2}
    # a fresh result reflects the new tree
    assert set(tree.multiple_common_subsequence().subsequences(2)) == {
        "abcde", "bcde", "cde", "de", "e"}


def test_bulk_iteration_invalidated_by_mutation():
    tree = GeneralizedSuffixTree(["abc", "abd"])
    gen = tree.bulk_multiple_common_subsequence()
    next(gen)
    tree.add("abe")
    with pytest.raises(RuntimeError, match="during iteration"):
        list(gen)


def test_suffixes_iteration_invalidated_by_mutation():
    tree = GeneralizedSuffixTree(["abc"])
    gen = tree.suffixes()
    next(gen)
    tree.add("xyz")
    with pytest.raises(RuntimeError, match="during iteration"):
        list(gen)


def test_completed_iteration_results_stay_valid():
    """Materialized results are plain values, unaffected by mutation."""
    tree = GeneralizedSuffixTree(["abc"])
    suffixes = list(tree.suffixes())
    tree.add("xyz")
    assert sorted(suffixes) == ["abc", "bc", "c"]


@pytest.mark.parametrize("seed", range(10))
def test_incremental_build_equals_fresh_build(seed):
    """Queries interleaved with insertions must not corrupt the tree.

    Each add() invalidates the lazy LCA/MCSA preprocessings; forcing
    queries between insertions exercises the invalidation/recompute
    cycle, and the final tree must be equivalent to one built in one go.
    """
    rng = random.Random(seed + 4000)
    alphabet = "ab" if seed % 2 == 0 else "abc"
    sequences = ["".join(rng.choice(alphabet)
                         for _ in range(rng.randint(1, 25)))
                 for _ in range(rng.randint(2, 6))]

    incremental = GeneralizedSuffixTree()
    for sequence in sequences:
        incremental.add(sequence)
        # force preprocessing between insertions
        list(incremental.bulk_multiple_common_subsequence())
        incremental.find(sequence[:2])
        list(incremental.suffixes())

    fresh = GeneralizedSuffixTree(sequences)

    assert sorted(incremental.suffixes()) == sorted(fresh.suffixes())
    assert (set(incremental.bulk_multiple_common_subsequence())
            == set(fresh.bulk_multiple_common_subsequence()))
    for _ in range(20):
        pattern = "".join(rng.choice(alphabet)
                          for _ in range(rng.randint(1, 6)))
        assert set(incremental.find(pattern)) == set(fresh.find(pattern))
