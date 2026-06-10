"""Bit-level operations on complete binary trees.

These primitives support the constant-time lowest common ancestor (LCA)
retrieval scheme of Schieber and Vishkin, as described in chapter 8 of
Dan Gusfield's book "Algorithms on Strings, Trees, and Sequences" (1997).

Nodes of the (conceptual) complete binary tree are identified by their
inorder traversal number, starting from 1. Bit positions are counted
from the right, starting from 1.

Python integers are arbitrary precision, which makes the tree-depth
parameter `d` of the original Scala implementation unnecessary: all
comparisons can be expressed with ``int.bit_length()``.
"""

from __future__ import annotations

from typing import Optional


def height(k: int) -> int:
    """Position of the least-significant 1-bit of ``k`` (0 for ``k == 0``).

    For a node of a complete binary tree identified by its inorder
    number, this is its height (leaves have height 1).

    Example:
        >>> height(8)  # 1000
        4
        >>> height(5)  # 101
        1
        >>> height(10)  # 1010
        2
    """
    return (k & -k).bit_length()


def cbt_ancestor(i: int, j: int) -> Optional[int]:
    """Return ``i`` or ``j`` if one is an ancestor of the other, else ``None``.

    ``i`` and ``j`` are inorder numbers in a complete binary tree.
    A node ``a`` is an ancestor of ``b`` iff the bits of ``a`` above its
    height position match those of ``b``, i.e. iff ``height(a)`` is at
    least the bit length of ``a ^ b``.

    Example:
        >>> cbt_ancestor(9, 10)
        10
        >>> cbt_ancestor(9, 6) is None
        True
    """
    if i == j:
        return i
    bl = (i ^ j).bit_length()
    if height(i) > height(j):
        return i if height(i) >= bl else None
    return j if height(j) >= bl else None


def cbt_lca(i: int, j: int) -> int:
    """Lowest common ancestor of two nodes of a complete binary tree.

    ``i`` and ``j`` are inorder numbers (starting from 1).

    Example:
        In the 7-node complete binary tree (root 4, leaves 1, 3, 5, 7):

        >>> cbt_lca(1, 3)
        2
        >>> cbt_lca(5, 7)
        6
        >>> cbt_lca(3, 5)
        4
    """
    ancestor = cbt_ancestor(i, j)
    if ancestor is not None:
        return ancestor
    # Take the common prefix of i and j, append a 1-bit and pad with zeros.
    shifting = (i ^ j).bit_length() - 1
    return ((i >> shifting) | 1) << shifting
