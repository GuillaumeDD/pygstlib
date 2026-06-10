"""Randomized cross-checks against naive reference implementations.

Small alphabets are used to maximize structure sharing in the tree
(deep internal nodes, suffix links, repeated subsequences).
"""

import random

import pytest

from pygstlib import GeneralizedSuffixTree, longest_subsequence


def naive_find(sequences, pattern):
    return {(sid, pos)
            for sid, seq in enumerate(sequences)
            for pos in range(len(seq) - len(pattern) + 1)
            if seq[pos:pos + len(pattern)] == pattern}


def naive_longest_common_substring(seq1, seq2):
    best = ""
    for i in range(len(seq1)):
        for j in range(i + 1, len(seq1) + 1):
            if len(seq1[i:j]) > len(best) and seq1[i:j] in seq2:
                best = seq1[i:j]
    return best or None


@pytest.mark.parametrize("seed", range(20))
def test_find_contains_and_suffixes(seed):
    rng = random.Random(seed)
    alphabet = "ab" if seed % 2 == 0 else "abc"
    sequences = ["".join(rng.choice(alphabet)
                         for _ in range(rng.randint(1, 30)))
                 for _ in range(rng.randint(1, 6))]
    tree = GeneralizedSuffixTree(sequences)

    assert tree.n_suffixes() == sum(len(s) for s in sequences)
    expected_suffixes = sorted(s[i:] for s in sequences
                               for i in range(len(s)))
    assert sorted(tree.suffixes()) == expected_suffixes

    for _ in range(50):
        pattern = "".join(rng.choice(alphabet)
                          for _ in range(rng.randint(1, 8)))
        expected = naive_find(sequences, pattern)
        assert set(tree.find(pattern)) == expected
        assert tree.contains(pattern) == bool(expected)


@pytest.mark.parametrize("seed", range(20))
def test_multiple_common_subsequence_counts(seed):
    rng = random.Random(seed + 1000)
    alphabet = "ab" if seed % 2 == 0 else "abc"
    sequences = ["".join(rng.choice(alphabet)
                         for _ in range(rng.randint(1, 25)))
                 for _ in range(rng.randint(2, 6))]
    tree = GeneralizedSuffixTree(sequences)

    bulk = list(tree.bulk_multiple_common_subsequence())
    # Soundness: every reported frequency is the true number of
    # distinct sequences containing the subsequence.
    for freq, subseq in bulk:
        true_freq = sum(1 for seq in sequences if subseq in seq)
        assert freq == true_freq, (subseq, freq, true_freq)
        assert freq > 1

    # Agreement between the two MCSP implementations.
    common = tree.multiple_common_subsequence()
    materialized = {(occ, subseq) for occ, subseq in common}
    assert materialized == set(bulk)

    # Completeness on the longest result: no common subsequence may be
    # longer than the longest reported one.
    for occ in common.occurrences:
        lengths = [len(s) for s in common.subsequences(occ)]
        assert common.longest(occ) == max(lengths)
        assert common.count(occ) == len(lengths)


@pytest.mark.parametrize("seed", range(30))
def test_longest_subsequence_against_naive(seed):
    rng = random.Random(seed + 2000)
    alphabet = "ab" if seed % 2 == 0 else "abcd"
    seq1 = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 25)))
    seq2 = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 25)))

    computed = longest_subsequence(seq1, seq2)
    expected = naive_longest_common_substring(seq1, seq2)
    if expected is None:
        assert computed is None
    else:
        # several longest substrings may exist; check length and presence
        assert computed is not None
        assert len(computed) == len(expected)
        assert computed in seq1 and computed in seq2


@pytest.mark.parametrize("seed", range(20))
def test_find_longest_common_subsequences_against_naive(seed):
    rng = random.Random(seed + 3000)
    alphabet = "ab" if seed % 2 == 0 else "abc"
    sequences = ["".join(rng.choice(alphabet)
                         for _ in range(rng.randint(1, 20)))
                 for _ in range(rng.randint(1, 5))]
    tree = GeneralizedSuffixTree(sequences)
    pattern = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 12)))

    results = tree.find_longest_common_subsequences(pattern)

    # Naive: for each start, longest prefix of pattern[start:] occurring
    # in some sequence.
    best = {}
    for start in range(len(pattern)):
        for end in range(len(pattern), start, -1):
            if naive_find(sequences, pattern[start:end]):
                best[start] = end
                break
    if not best:
        assert results == []
        return
    max_len = max(end - start for start, end in best.items())
    expected = [(start, end, naive_find(sequences, pattern[start:end]))
                for start, end in sorted(best.items())
                if end - start == max_len]
    assert sorted(results) == expected
