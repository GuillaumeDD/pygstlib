"""Port of GeneralizedSuffixTreeTest."""

from pathlib import Path

import pytest

from pygstlib import GeneralizedSuffixTree, longest_subsequence

CONTENT = ["axa", "axabxb", "axabxb", "mississippi", "banana",
           "abcdefghijklmnopqrstuvwxyz"]


@pytest.fixture
def stree():
    return GeneralizedSuffixTree(CONTENT)


def all_suffixes(sequences):
    return [seq[start:] for seq in sequences for start in range(len(seq))]


def test_empty_generalized_suffix_tree():
    empty_tree = GeneralizedSuffixTree([])

    assert list(empty_tree.full_sequences()) == []
    assert list(empty_tree.bulk_multiple_common_subsequence()) == []
    assert list(empty_tree.suffixes()) == []

    assert empty_tree.n_suffixes() == 0
    assert len(empty_tree) == 0

    assert not empty_tree.contains([""])

    common = empty_tree.multiple_common_subsequence()
    assert common.occurrences == set()
    assert common.count(2) == 0
    assert common.longest(2) == 0
    assert list(common.subsequences(2)) == []


def test_contains(stree):
    for suffix in all_suffixes(CONTENT):
        assert stree.contains(suffix)
        assert suffix in stree

    assert not stree.contains("test")


def test_find(stree):
    solutions01 = {(0, 2), (0, 0), (1, 0), (1, 2), (2, 0), (2, 2), (4, 1),
                   (4, 3), (4, 5), (5, 0)}
    test_solutions01 = stree.find("a")
    assert len(test_solutions01) == len(solutions01)
    assert set(test_solutions01) == solutions01

    solutions02 = {(1, 2), (2, 2), (5, 0)}
    test_solutions02 = stree.find("ab")
    assert len(test_solutions02) == len(solutions02)
    assert set(test_solutions02) == solutions02


def test_find_longest_common_subsequences(stree):
    # Inexisting sequence
    assert stree.find_longest_common_subsequences("123456789") == []

    # Existing sub-sequence: "an" in 'banana'
    results02 = stree.find_longest_common_subsequences("orange")
    assert len(results02) == 1
    start02, end02, positions02 = results02[0]
    assert start02 == 2
    assert end02 == 4
    assert positions02 == {(4, 1), (4, 3)}

    # Several sub-sequences of the same (maximal) size: "ax", "xa", "an"
    results02b = stree.find_longest_common_subsequences("ax xa an z")
    assert len(results02b) == 3
    assert (0, 2, {(0, 0), (1, 0), (2, 0)}) in results02b
    assert (3, 5, {(0, 1), (1, 1), (2, 1)}) in results02b
    assert (6, 8, {(4, 1), (4, 3)}) in results02b

    # Existing full pattern: "ssissi" in 'mississippi'
    results03 = stree.find_longest_common_subsequences("ssissi")
    assert len(results03) == 1
    start03, end03, positions03 = results03[0]
    assert start03 == 0
    assert end03 == 6
    assert positions03 == {(3, 2)}

    # Existing full pattern: "i"
    results04 = stree.find_longest_common_subsequences("i")
    assert len(results04) == 1
    start04, end04, positions04 = results04[0]
    assert start04 == 0
    assert end04 == 1
    assert positions04 == {(3, 7), (3, 4), (3, 1), (3, 10),  # 'mississippi'
                           (5, 8)}  # 'abcdefghijklmnopqrstuvwxyz'


def test_find_longest_common_subsequences_documentation_example():
    stree = GeneralizedSuffixTree([
        ["Scala", "is", "awesome", "!"],
        ["Programming", "is", "awesome", "."],
        ["Scala", "is", "cool", "!"],
    ])

    pattern = ["Well", ",", "Scala", "is", "...", "cool", "!"]
    results = stree.find_longest_common_subsequences(pattern)
    assert len(results) == 2
    assert (2, 4, {(0, 0), (2, 0)}) in results
    assert (5, 7, {(2, 2)}) in results


def test_suffixes(stree):
    expected = all_suffixes(CONTENT)
    computed = list(stree.suffixes())
    assert stree.n_suffixes() == len(expected)
    assert sorted(computed) == sorted(expected)

    seq = ["#BEGIN#", "ha", ",", "ha", ",", "ha", ",", "ha", ",", "ha", ",",
           "ha", ",", "ha", ","]
    expected = [seq[start:] for start in range(len(seq))]
    stree2 = GeneralizedSuffixTree([seq])
    computed = list(stree2.suffixes())
    assert stree2.n_suffixes() == len(expected)
    assert sorted(computed) == sorted(expected)


def test_full_sequences(stree):
    assert list(stree.full_sequences()) == CONTENT


def test_multiple_common_subsequence():
    stree = GeneralizedSuffixTree(["abcde", "abcde"])
    result = stree.multiple_common_subsequence()

    assert result.count(1) == 0
    assert result.count(2) == 5
    assert result.count(3) == 0

    assert result.longest(1) == 0
    assert result.longest(2) == 5
    assert result.longest(3) == 0

    subsequences = set(result.subsequences(2))
    assert subsequences == {"abcde", "bcde", "cde", "de", "e"}
    # longest first
    assert [len(s) for s in result.subsequences(2)] == [5, 4, 3, 2, 1]

    stree1 = GeneralizedSuffixTree([
        ["Hello", "world", "!"],
        ["Hello", "Bob", "!"],
        ["You", "look", "good", "today"],
        ["You", "are", "very", "good", "today"],
        ["You", "are", "very", "nice", "today"],
        ["I", "was", "nice", "yesterday"],
    ])
    result1 = stree1.multiple_common_subsequence()

    assert result1.count(1) == 0
    assert result1.count(2) == 7
    assert result1.count(3) == 2

    assert result1.longest(1) == 0
    assert result1.longest(2) == 3
    assert result1.longest(3) == 1

    in2 = list(result1.subsequences(2))
    assert ["Hello"] in in2
    assert ["!"] in in2
    assert ["good", "today"] in in2
    assert ["nice"] in in2
    assert ["You", "are", "very"] in in2
    assert ["are", "very"] in in2
    assert ["very"] in in2

    in3 = list(result1.subsequences(3))
    assert ["You"] in in3
    assert ["today"] in in3

    assert result1.occurrences == {2, 3}


def test_bulk_multiple_common_subsequence():
    stree = GeneralizedSuffixTree([
        ["Hello", "world", "!"],
        ["Hello", "Bob", "!"],
        ["You", "look", "good", "today"],
        ["You", "are", "very", "good", "today"],
        ["You", "are", "very", "nice", "today"],
        ["I", "was", "nice", "yesterday"],
    ])

    result = list(stree.bulk_multiple_common_subsequence())
    assert len(result) == 9, str(result)

    assert (2, ["Hello"]) in result
    assert (2, ["!"]) in result
    assert (2, ["good", "today"]) in result
    assert (2, ["nice"]) in result
    assert (2, ["You", "are", "very"]) in result
    assert (2, ["are", "very"]) in result
    assert (2, ["very"]) in result

    assert (3, ["You"]) in result
    assert (3, ["today"]) in result


def test_multiple_common_subsequence_problem_on_database():
    """The two MCSP methods must agree on a realistic database."""
    database = Path(__file__).parent / "data" / "database_utterances.txt"
    stree = GeneralizedSuffixTree()
    with database.open(encoding="utf-8") as lines:
        for line in lines:
            utterance = tuple(line.strip().split())
            stree.add(utterance)

    result1 = {(freq, pattern)
               for freq, pattern in stree.multiple_common_subsequence()}
    result2 = set(stree.bulk_multiple_common_subsequence())
    assert result1 == result2
    assert len(result1) > 0


def test_longest_subsequence():
    assert longest_subsequence("test", "lol") is None

    assert longest_subsequence("hello", "hell no") == "hell"

    seq1 = ["Hi", "my", "name", "is", "Alice"]
    seq2 = ["Hello", "my", "name", "is", "Bob"]
    assert longest_subsequence(seq1, seq2) == ["my", "name", "is"]

    seq1 = ["#BEGIN#", "i", "am", "not"]
    seq2 = ["#BEGIN#", "ha", ",", "ha", ",", "ha", ",", "ha", ",", "ha", ",",
            "ha", ",", "ha", ","]
    assert longest_subsequence(seq1, seq2) == ["#BEGIN#"]

    assert longest_subsequence(["wanda"], seq2) is None
