"""Port of BinaryOperationsTest (the operations still in use)."""

from pygstlib._bits import cbt_ancestor, cbt_lca, height


def test_height():
    assert height(8) == 4  # 1000
    assert height(5) == 1  # 101
    assert height(4) == 3  # 100
    assert height(1) == 1  # 1
    assert height(10) == 2  # 1010


def test_cbt_ancestor():
    assert cbt_ancestor(9, 6) is None
    assert cbt_ancestor(6, 9) is None
    assert cbt_ancestor(9, 10) == 10
    assert cbt_ancestor(10, 9) == 10
    assert cbt_ancestor(7, 8) == 8
    assert cbt_ancestor(8, 7) == 8
    assert cbt_ancestor(7, 7) == 7


def test_cbt_lca():
    #                   100(4)
    #          010(2)           110(6)
    #     001(1)    011(3)  101(5)    111(7)
    assert cbt_lca(4, 2) == 4
    assert cbt_lca(2, 4) == 4
    assert cbt_lca(4, 1) == 4
    assert cbt_lca(1, 4) == 4
    assert cbt_lca(4, 3) == 4
    assert cbt_lca(3, 4) == 4

    assert cbt_lca(4, 5) == 4
    assert cbt_lca(5, 4) == 4
    assert cbt_lca(4, 6) == 4
    assert cbt_lca(6, 4) == 4
    assert cbt_lca(4, 7) == 4
    assert cbt_lca(7, 4) == 4

    assert cbt_lca(1, 3) == 2
    assert cbt_lca(3, 1) == 2
    assert cbt_lca(5, 7) == 6
    assert cbt_lca(7, 5) == 6

    assert cbt_lca(3, 5) == 4
    assert cbt_lca(5, 3) == 4
    assert cbt_lca(1, 7) == 4
    assert cbt_lca(7, 1) == 4
