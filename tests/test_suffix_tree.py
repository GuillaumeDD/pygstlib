"""SuffixTree tests (from the gstlib README examples)."""

import pytest

from pygstlib import GeneralizedSuffixTree, SuffixTree


def test_string_suffix_tree():
    text = "String to be searched"
    stree = SuffixTree(text)

    assert stree.contains("to be")
    assert "to be" in stree

    indexes = stree.find("to be")
    assert indexes == [7]
    first = indexes[0]
    assert stree.sequence[first:first + len("to be")] == "to be"

    assert sorted(stree.suffixes()) == sorted(
        text[i:] for i in range(len(text)))


def test_token_suffix_tree():
    sentence = "String to be searched".split(" ")
    stree = SuffixTree(sentence)

    pattern = ["be", "searched"]
    assert stree.contains(pattern)
    indexes = stree.find(pattern)
    assert indexes == [2]
    first = indexes[0]
    assert stree.sequence[first:first + len(pattern)] == pattern

    assert not stree.contains(["hello", "world", "!"])


def test_empty_suffix_tree():
    stree = SuffixTree("")
    assert list(stree.suffixes()) == []
    assert stree.find("a") == []
    assert not stree.contains("a")


def test_generalized_suffix_tree_readme_example():
    utterances = [
        ["Hello", "world", "!"],
        ["How", "are", "you", "today", "?"],
        ["How", "are", "you", "doing", "?"],
        ["are", "you", "there", "?"],
        ["What", "a", "beautiful", "world", "!"],
    ]
    gstree = GeneralizedSuffixTree(utterances)

    assert set(gstree.find(["are", "you"])) == {(2, 1), (1, 1), (3, 0)}

    common = {(freq, tuple(subseq))
              for freq, subseq in gstree.bulk_multiple_common_subsequence()}
    assert common == {
        (3, ("are", "you")),
        (2, ("!",)),
        (3, ("?",)),
        (2, ("How", "are", "you")),
        (3, ("you",)),
        (2, ("world", "!")),
    }

    gstree2 = GeneralizedSuffixTree(
        ["ABCDEF", "CDE", "EFGHIJK", "LMNOPQRST", "STUVWXYZ"])
    assert gstree2.contains("E")
    assert set(gstree2.find("E")) == {(2, 0), (0, 4), (1, 2)}


def test_rejects_plain_string_argument():
    with pytest.raises(TypeError):
        GeneralizedSuffixTree("abc")
