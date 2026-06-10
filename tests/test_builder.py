"""Port of GeneralizedSuffixTreeBuilderTest (incremental building)."""

from pygstlib import GeneralizedSuffixTree


def test_add_result_and_clear():
    stree = GeneralizedSuffixTree()

    # Empty tree
    assert len(stree) == 0
    assert stree.n_suffixes() == 0

    stree.clear()

    # Non-empty tree
    stree.add("hello").add("world").add("!")
    assert len(stree) == 3
    assert stree.get_sequence(0) == "hello"
    assert stree.get_sequence(1) == "world"
    assert stree.get_sequence(2) == "!"

    assert stree.find("orl") == [(1, 1)]

    # Clearing the tree
    stree.clear()
    stree.add("foo")
    stree.add("bar")
    assert len(stree) == 2
    assert stree.get_sequence(0) == "foo"
    assert stree.get_sequence(1) == "bar"

    assert stree.find("orl") == []
    assert stree.find("r") == [(1, 2)]


def test_add_many():
    utterances = [
        ["foo", "bar"],
        ["hello", "world", "!"],
        ["a", "nice", "library", "."],
    ]
    stree = GeneralizedSuffixTree(iter(utterances))
    assert len(stree) == 3
    assert stree.get_sequence(0) == ["foo", "bar"]
    assert stree.get_sequence(1) == ["hello", "world", "!"]
    assert stree.get_sequence(2) == ["a", "nice", "library", "."]


def test_interleaved_queries_and_insertions():
    """Pre-processings must be recomputed after each insertion."""
    stree = GeneralizedSuffixTree()
    stree.add("abcde")
    assert list(stree.multiple_common_subsequence().subsequences(2)) == []

    stree.add("abcde")
    result = stree.multiple_common_subsequence()
    assert set(result.subsequences(2)) == {"abcde", "bcde", "cde", "de", "e"}

    stree.add("xbcdey")
    result = stree.multiple_common_subsequence()
    assert result.longest(3) == 4  # "bcde"
    assert "bcde" in set(result.subsequences(3))
