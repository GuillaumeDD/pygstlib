"""Generalized suffix tree for sequences of hashable items.

Python port of gstlib (https://github.com/GuillaumeDD/gstlib).

It implements the following algorithms from the book "Algorithms on
Strings, Trees, and Sequences: Computer Science and Computational
Biology" by D. Gusfield:

- Ukkonen's algorithm for building generalized suffix trees;
- constant-time lowest common ancestor (LCA) retrieval (Schieber and
  Vishkin approach) via a linear-time preprocessing of the tree;
- a linear-time solution to the multiple common substring problem
  (Lucas Hui approach).

Contracts:

- A *sequence* may be a ``str``, ``list``, ``tuple`` or any sliceable
  sequence type; its *items* must be hashable and support equality.
- Results (suffixes, common subsequences, ...) are returned with the
  same type as the inserted sequences whenever possible: ``str`` input
  gives ``str`` output, ``list`` gives ``list``, other types are
  rebuilt by calling the type with a list of items (falling back to a
  plain ``list`` if that fails).
- All sequences of a tree must share the same type; mixing types
  raises ``TypeError``.
- All positions exposed through the public API are 0-based; sequences
  are identified by their insertion order (``seq_id``, from 0).
- Mutating a tree (``add``, ``clear``) invalidates live iterators and
  ``CommonSubsequences`` results, which then raise ``RuntimeError``.
- Trees are not thread-safe, even for concurrent reads: queries
  lazily (re)compute internal preprocessing structures.

Internally, edge labels are stored as 1-based inclusive
``(start, end)`` positions into a stored sequence, exactly as in the
original implementation; ``end == END`` (-1) denotes an open edge
running to the (growing) end of the sequence.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Iterator, Sequence
from typing import Generic, TypeVar, Union

from ._bits import cbt_lca, height

SeqT = TypeVar("SeqT", bound=Sequence)

END = -1


class _Terminal:
    """Unique end-of-sequence symbol.

    One instance is appended (virtually) to each inserted sequence so
    that every suffix ends at a leaf. Instances compare and hash by
    identity, so they can never be equal to a user-provided item nor to
    the terminal of another sequence.
    """

    __slots__ = ("seq_id",)

    def __init__(self, seq_id: int) -> None:
        self.seq_id = seq_id

    def __repr__(self) -> str:
        return f"${self.seq_id}"


class _Root:
    __slots__ = ("children", "dfs")
    is_root = True
    is_leaf = False
    parent = None
    suffix_link = None

    def __init__(self) -> None:
        self.children: dict[Hashable, _NonRoot] = {}
        self.dfs = 0


class _Internal:
    __slots__ = ("parent", "children", "seq_id", "start", "end",
                 "suffix_link", "dfs")
    is_root = False
    is_leaf = False

    def __init__(self, parent: _Node, seq_id: int, start: int,
                 end: int) -> None:
        self.parent = parent
        self.children: dict[Hashable, _NonRoot] = {}
        self.seq_id = seq_id
        self.start = start
        self.end = end
        self.suffix_link: _Node | None = None
        self.dfs = 0


class _Leaf:
    """Leaf node; ``n`` is the 1-based start position of its suffix."""

    __slots__ = ("parent", "seq_id", "start", "n", "dfs")
    is_root = False
    is_leaf = True
    suffix_link = None
    end = END

    def __init__(self, parent: _Node, seq_id: int, start: int,
                 n: int) -> None:
        self.parent = parent
        self.seq_id = seq_id
        self.start = start
        self.n = n
        self.dfs = 0


_NonRoot = Union[_Internal, _Leaf]
_Node = Union[_Root, _Internal, _Leaf]


def _subtree_leaves(node: _Node) -> list[_Leaf]:
    out = []
    stack: list[_Node] = [node]
    while stack:
        cur = stack.pop()
        if cur.is_leaf:
            out.append(cur)
        else:
            stack.extend(cur.children.values())
    return out


class GeneralizedSuffixTree(Generic[SeqT]):
    """A generalized suffix tree over several sequences of hashable items.

    Sequences can be supplied at construction time or inserted
    incrementally with :meth:`add`; queries and insertions can be
    freely interleaved (preprocessings are recomputed lazily).

    Example:
        >>> tree = GeneralizedSuffixTree(["ABCDEF", "CDE"])
        >>> tree.find("CD")
        [(1, 0), (0, 2)]
        >>> "BCD" in tree
        True
    """

    def __init__(self, sequences: Iterable[SeqT] = ()) -> None:
        """Build a tree containing the given sequences.

        Args:
            sequences: Iterable of sequences to insert. Note that a
                plain string is rejected (it would be interpreted as an
                iterable of 1-character sequences): wrap it in a list.

        Raises:
            TypeError: If ``sequences`` is a single string.
        """
        if isinstance(sequences, str):
            raise TypeError(
                "expected an iterable of sequences, got a single string; "
                f"use GeneralizedSuffixTree([{sequences!r}])")
        self._root = _Root()
        self._seqs: list[SeqT] = []
        self._terminals: list[_Terminal] = []
        self._leaves: list[_Leaf] = []
        self._seq_type: type | None = None
        # Modification counter: bumped by every effective mutation so
        # that live iterators and result objects can fail fast instead
        # of silently using a stale or mutated tree.
        self._version = 0
        # Constant-time LCA retrieval structures (Schieber & Vishkin)
        self._lca_ready = False
        self._dfs_nodes: list[_Node] = []  # by depth-first number (1-based)
        self._I: list[int] = []  # dfs -> dfs of max-height node in subtree
        self._L: list[int] = []  # run identifier -> dfs of the run leader
        self._A: list[int] = []  # dfs -> bitmap of ancestor run heights
        # Multiple common subsequence structures (Hui)
        self._mcsa_ready = False
        self._C: list[int] = []  # dfs -> number of distinct sequence ids below
        for sequence in sequences:
            self.add(sequence)

    # ------------------------------------------------------------------
    # Sequence storage
    # ------------------------------------------------------------------
    def _witem(self, seq_id: int, idx: int) -> Hashable:
        """0-based item of the terminal-extended ("wrapped") sequence."""
        seq = self._seqs[seq_id]
        return seq[idx] if idx < len(seq) else self._terminals[seq_id]

    def _wlen(self, seq_id: int) -> int:
        """Length of a stored sequence including its terminal symbol."""
        return len(self._seqs[seq_id]) + 1

    def _edge_len(self, node: _NonRoot, current_id: int | None,
                  current_end: int) -> int:
        """Length of the edge label leading to ``node``.

        During the insertion of sequence ``current_id``, open edges of
        that sequence implicitly stop at position ``current_end`` (the
        ``i`` of the current phase); open edges of previously inserted
        sequences run to their terminal symbol.
        """
        end = node.end
        if end != END:
            return end - node.start + 1
        if node.seq_id == current_id:
            return current_end - node.start + 1
        return len(self._seqs[node.seq_id]) + 2 - node.start

    def _start_key(self, node: _NonRoot) -> Hashable:
        """First item of the edge label leading to ``node``."""
        return self._witem(node.seq_id, node.start - 1)

    # ------------------------------------------------------------------
    # Tree walks
    # ------------------------------------------------------------------
    def _walk_down_until_unmatch(
            self, s_seq: Sequence, s_term: _Terminal | None,
            start_index: int, end_index: int,
            current_id: int | None,
            current_end: int) -> tuple[_NonRoot, int, int] | None:
        """Walk down from the root following ``s`` until a mismatch.

        ``s`` is ``s_seq`` virtually extended with ``s_term`` (``None``
        when searching a plain pattern).

        Args:
            s_seq: The searched sequence.
            s_term: Terminal symbol virtually appended to ``s_seq``.
            start_index: 0-based inclusive start of the search in ``s``.
            end_index: 0-based inclusive end of the search in ``s``.
            current_id: Sequence being inserted (see :meth:`_edge_len`).
            current_end: Current phase end (see :meth:`_edge_len`).

        Returns:
            ``None`` when not even the first item matches, else a
            triple ``(node, n_items_left, gap)`` where ``n_items_left``
            is the number of unmatched items left in ``s`` and ``gap``
            the number of edge items left to reach ``node`` (0 means
            the match ends exactly at ``node``).
        """
        seqs = self._seqs
        terms = self._terminals
        s_len = len(s_seq)

        item = s_seq[start_index] if start_index < s_len else s_term
        cur = self._root.children.get(item)
        if cur is None:
            return None
        s_start = start_index
        while True:
            edge_len = self._edge_len(cur, current_id, current_end)
            seq = seqs[cur.seq_id]
            real_len = len(seq)
            term = terms[cur.seq_id]
            base = cur.start - 1
            idx = 0
            while idx < edge_len:
                s_pos = s_start + idx
                if s_pos > end_index:
                    break
                pos = base + idx
                if ((s_seq[s_pos] if s_pos < s_len else s_term)
                        != (seq[pos] if pos < real_len else term)):
                    break
                idx += 1
            new_start = s_start + idx
            if new_start > end_index:
                # the searched sequence is exhausted
                return cur, 0, edge_len - idx
            n_left = end_index - new_start + 1
            if idx < edge_len:
                # mismatch in the middle of the edge
                return cur, n_left, edge_len - idx
            # the edge is exhausted: continue below if possible
            item = s_seq[new_start] if new_start < s_len else s_term
            child = cur.children.get(item)
            if child is None:
                return cur, n_left, 0
            cur = child
            s_start = new_start

    def _walk_down(self, node: _Node, y_seq_id: int, start_index: int,
                   end_index: int, current_id: int | None,
                   current_end: int) -> tuple[_NonRoot, int]:
        """Skip/count walk from ``node`` following a stored sequence.

        The path is known to exist in the tree, so only the first item
        of each edge is compared; edges are then skipped in constant
        time.

        Returns:
            A pair ``(node, gap)``; ``gap`` as in
            :meth:`_walk_down_until_unmatch`.
        """
        witem = self._witem
        cur = node
        s_start = start_index
        first = True
        while True:
            if not first and s_start > end_index:
                return cur, 0
            child = cur.children[witem(y_seq_id, s_start)]
            size = self._edge_len(child, current_id, current_end)
            seq_size = end_index - s_start + 1
            if seq_size < size:
                # the sequence ends in the middle of this edge
                return child, size - seq_size
            cur = child
            s_start += size
            first = False

    # ------------------------------------------------------------------
    # Insertion (Ukkonen's algorithm)
    # ------------------------------------------------------------------
    def add(self, sequence: SeqT) -> GeneralizedSuffixTree[SeqT]:
        """Insert a sequence (Ukkonen's algorithm, amortized linear time).

        Args:
            sequence: The sequence to insert. Empty sequences are
                ignored. All sequences of a tree must share the same
                type.

        Returns:
            The tree itself, so that calls can be chained.

        Raises:
            TypeError: If the sequence type differs from the type of
                the previously inserted sequences.

        Example:
            >>> tree = GeneralizedSuffixTree()
            >>> _ = tree.add("foo").add("bar")
            >>> "oo" in tree, "ba" in tree, "hello" in tree
            (True, True, False)
        """
        if len(sequence) == 0:
            return self
        if self._seq_type is None:
            self._seq_type = type(sequence)
        elif type(sequence) is not self._seq_type:
            raise TypeError(
                f"cannot insert a {type(sequence).__name__} into a tree "
                f"of {self._seq_type.__name__} sequences; a tree supports "
                "a single sequence type")
        self._version += 1
        # pre-processings will need to be recomputed
        self._lca_ready = False
        self._mcsa_ready = False

        seq_id = len(self._seqs)
        terminal = _Terminal(seq_id)
        self._seqs.append(sequence)
        self._terminals.append(terminal)

        real_len = len(sequence)
        m = real_len + 1  # length including the terminal symbol

        root = self._root
        leaves = self._leaves
        witem = self._witem

        def sitem(i):
            """0-based item of the wrapped sequence being inserted."""
            return sequence[i] if i < real_len else terminal

        # Research of the starting node: skip the part of the sequence
        # already present in the tree (the first mismatching phase).
        res = self._walk_down_until_unmatch(sequence, terminal, 0, m - 1,
                                            seq_id, 0)
        if res is None:
            leaf = _Leaf(root, seq_id, 1, 1)
            root.children[sitem(0)] = leaf
            leaves.append(leaf)
            starting_node, starting_i, starting_gap = leaf, 1, 0
        else:
            node, n_left, gap = res
            starting_node, starting_i, starting_gap = node, m - n_left, gap

        # Node where the last extension S[j..i]S(i+1) was carried out.
        last_extension: _NonRoot = starting_node
        last_extension_gap = starting_gap

        # Node at (exact_match) or below (not exact_match) S[j-1..i],
        # together with a copy of the label of the edge leading to it
        # taken at extension j-1 (the node label may be mutated later).
        active_node: _NonRoot = last_extension
        exact_match = True
        anl_sid = active_node.seq_id
        anl_from = active_node.start
        anl_to = active_node.end

        # Internal node created by extension j-1 (rule 2), if any: it
        # still needs a suffix link to the node found by extension j.
        w: _Internal | None = None

        def save_active(node, exact):
            nonlocal active_node, exact_match, anl_sid, anl_from, anl_to
            active_node = node
            exact_match = exact
            anl_sid = node.seq_id
            anl_from = node.start
            anl_to = node.end

        def build_suffix_link(to_node):
            nonlocal w
            if w is not None:
                w.suffix_link = to_node
            w = None

        def find_node_to_extend(i, j, ji):
            """Find the node at or below the end of S[j..i].

            Returns ``(node, gap)`` where ``gap`` is the number of edge
            items between the end of S[j..i] and ``node``.
            """
            if j == ji:
                # The previous phase ended its explicit extensions at
                # S[j*..i]: no up-walking or suffix link is needed.
                return last_extension, last_extension_gap

            # Find the first node v at or above the end of S[j-1..i]
            # that has a suffix link or is the root.
            if exact_match:
                if active_node.suffix_link is not None:
                    v = active_node
                else:
                    v = active_node.parent
            else:
                v = active_node.parent

            if v is root:
                if j == i + 1:
                    # extension i+1 inserts the single item S(i+1)
                    return root, 0
                # Follow the path S[j..i] from the root. It is already
                # in the tree (it was put there by extension j of an
                # earlier phase), so the skip/count walk applies; an
                # item-by-item walk here would make degenerate inputs
                # (e.g. "a"*n) quadratic.
                return self._walk_down(root, seq_id, j - 1, i - 1,
                                       seq_id, i)

            # Follow the suffix link from v, then walk down the string y
            # between v and the end of S[j-1..i].
            sv = v.suffix_link
            if v is active_node:
                # y is empty
                return sv, 0
            if anl_sid == seq_id:
                y_end = i if anl_to == END else anl_to
            else:
                y_end = self._wlen(anl_sid) if anl_to == END else anl_to
            return self._walk_down(sv, anl_sid, anl_from - 1, y_end - 1,
                                   seq_id, i)

        def extend_node(found, path_gap, j, i):
            """Apply the suffix extension rules; True when rule 3 fired."""
            nonlocal last_extension, last_extension_gap, w
            siplus1 = sitem(i)  # the item S(i+1)

            if found is root:
                # Special case: S[j..i] is empty, insert the single
                # item S(i+1) below the root (unless already there).
                if siplus1 in root.children:
                    rule3 = True
                else:
                    leaf = _Leaf(root, seq_id, i + 1, j)
                    leaves.append(leaf)
                    root.children[siplus1] = leaf
                    last_extension, last_extension_gap = leaf, 0
                    save_active(leaf, False)
                    rule3 = False
                build_suffix_link(root)
                return rule3

            if path_gap == 0:
                # The path S[j..i] ends exactly at a node.
                if found.is_leaf:
                    # Rule 1: the open leaf edge grows implicitly.
                    last_extension, last_extension_gap = found, 0
                    save_active(found, False)
                    w = None
                    return False
                save_active(found, True)
                if siplus1 in found.children:
                    rule3 = True
                else:
                    # Rule 2: add a leaf edge labeled S(i+1).
                    leaf = _Leaf(found, seq_id, i + 1, j)
                    leaves.append(leaf)
                    last_extension, last_extension_gap = leaf, 0
                    found.children[siplus1] = leaf
                    rule3 = False
                build_suffix_link(found)
                w = None
                return rule3

            # The path S[j..i] ends in the middle of the edge to `found`.
            label_index_after = (found.start
                                 + self._edge_len(found, seq_id, i)
                                 - path_gap)
            next_item = witem(found.seq_id, label_index_after - 1)
            if next_item == siplus1:
                # Rule 3: S[j..i]S(i+1) is already in the tree.
                build_suffix_link(found)
                w = None
                return True

            # Rule 2: split the edge with a new internal node whose path
            # is S[j..i], and hang a new leaf edge labeled S(i+1) on it.
            parent = found.parent
            new_internal = _Internal(parent, found.seq_id, found.start,
                                     label_index_after - 1)
            parent.children[self._start_key(new_internal)] = new_internal
            found.parent = new_internal
            found.start = label_index_after
            new_internal.children[self._start_key(found)] = found

            build_suffix_link(new_internal)
            save_active(new_internal, True)

            leaf = _Leaf(new_internal, seq_id, i + 1, j)
            leaves.append(leaf)
            last_extension, last_extension_gap = leaf, 0
            new_internal.children[siplus1] = leaf

            # The next extension must link this node to its suffix.
            w = new_internal
            return False

        # Core algorithm: phases i+1 insert S(i+1), extensions j ensure
        # that S[j..i]S(i+1) is in the tree.
        ji = 1  # index j of the last explicit extension of the previous phase
        i = starting_i
        while i <= m - 1:
            j = ji
            rule3 = False
            while j <= i + 1 and not rule3:
                found, path_gap = find_node_to_extend(i, j, ji)
                rule3 = extend_node(found, path_gap, j, i)
                j += 1
            ji = j - 2 if rule3 else j - 1
            i += 1
        return self

    insert = add

    def clear(self) -> GeneralizedSuffixTree[SeqT]:
        """Remove every sequence from the tree."""
        self._version += 1
        self._root = _Root()
        self._seqs = []
        self._terminals = []
        self._leaves = []
        self._seq_type = None
        self._lca_ready = False
        self._mcsa_ready = False
        return self

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------
    def __len__(self) -> int:
        """Number of sequences in the tree."""
        return len(self._seqs)

    def __repr__(self) -> str:
        return (f"<{type(self).__name__}: {len(self._seqs)} sequences, "
                f"{self.n_suffixes()} suffixes>")

    def get_sequence(self, seq_id: int) -> SeqT:
        """Retrieve a sequence by its ID (insertion order, from 0)."""
        return self._seqs[seq_id]

    def full_sequences(self) -> Iterator[SeqT]:
        """Iterator over the sequences of the tree."""
        return iter(self._seqs)

    def n_suffixes(self) -> int:
        """Number of (non-empty) suffixes in the tree.

        Example:
            >>> GeneralizedSuffixTree(["abc", "de"]).n_suffixes()
            5
        """
        return len(self._leaves) - len(self._seqs)

    def find(self, pattern: Sequence) -> list[tuple[int, int]]:
        """Determine the occurrences of a pattern in the tree.

        Args:
            pattern: The searched sequence of items.

        Returns:
            A list of ``(seq_id, position)`` pairs, one per occurrence,
            where ``position`` is a 0-based starting index. Empty when
            the pattern does not occur.

        Example:
            >>> tree = GeneralizedSuffixTree(["banana"])
            >>> sorted(tree.find("an"))
            [(0, 1), (0, 3)]
        """
        if not self._seqs or len(pattern) == 0:
            return []
        res = self._walk_down_until_unmatch(pattern, None, 0,
                                            len(pattern) - 1, None, 0)
        if res is None or res[1] > 0:
            return []
        return [(leaf.seq_id, leaf.n - 1) for leaf in _subtree_leaves(res[0])]

    def contains(self, pattern: Sequence) -> bool:
        """Determine whether a pattern occurs in one of the sequences.

        Also available as the ``in`` operator.

        Example:
            >>> tree = GeneralizedSuffixTree(["banana"])
            >>> tree.contains("nan")
            True
            >>> "xyz" in tree
            False
        """
        if not self._seqs or len(pattern) == 0:
            return False
        res = self._walk_down_until_unmatch(pattern, None, 0,
                                            len(pattern) - 1, None, 0)
        return res is not None and res[1] == 0

    __contains__ = contains

    def find_longest_common_subsequences(
            self, pattern: Sequence) -> list[tuple[int, int,
                                                   set[tuple[int, int]]]]:
        """Longest common subsequences between a pattern and the tree.

        Args:
            pattern: The sequence of items to compare against the tree.

        Returns:
            A list of ``(start, end, positions)`` triples where
            ``pattern[start:end]`` is a longest subsequence of the
            pattern occurring in the tree and ``positions`` is the set
            of ``(seq_id, position)`` of its occurrences. Empty when no
            item of the pattern occurs in the tree.

        Example:
            >>> tree = GeneralizedSuffixTree(["banana"])
            >>> tree.find_longest_common_subsequences("ananas")
            [(0, 5, {(0, 1)})]
        """
        plen = len(pattern)
        if not self._seqs or plen == 0:
            return []
        end_index = plen - 1
        results = []
        max_size = 0
        # For every suffix of the pattern, search its longest prefix
        # present in the tree; keep only the longest matches.
        for start_i in range(plen):
            res = self._walk_down_until_unmatch(pattern, None, start_i,
                                                end_index, None, 0)
            if res is None:
                continue
            if max_size >= plen - start_i + 1:
                continue
            node, n_left, _gap = res
            end = end_index - n_left + 1
            if end - start_i > max_size:
                max_size = end - start_i
            positions = {(leaf.seq_id, leaf.n - 1)
                         for leaf in _subtree_leaves(node)}
            results.append((start_i, end, positions))
        return [r for r in results if r[1] - r[0] == max_size]

    def suffixes(self) -> Iterator[SeqT]:
        """Iterator over the (non-empty) suffixes of the tree.

        Raises:
            RuntimeError: If the tree is modified during iteration.

        Example:
            >>> tree = GeneralizedSuffixTree(["abc"])
            >>> sorted(tree.suffixes())
            ['abc', 'bc', 'c']
        """
        version = self._version
        seqs = self._seqs
        for leaf in self._leaves:
            if self._version != version:
                raise RuntimeError(
                    "generalized suffix tree modified during iteration")
            parts = []
            cur = leaf
            while not cur.is_root:
                to = cur.end
                if to == END:
                    # exclude the terminal symbol
                    to = len(seqs[cur.seq_id])
                parts.append((cur.seq_id, cur.start, to))
                cur = cur.parent
            if sum(t - f + 1 for _, f, t in parts) > 0:
                parts.reverse()
                yield self._concat(parts)

    # ------------------------------------------------------------------
    # Label materialization
    # ------------------------------------------------------------------
    def _concat(self, parts: Sequence[tuple[int, int, int]]) -> SeqT:
        """Build a sequence value from ``(seq_id, from, to)`` labels.

        Labels are 1-based inclusive; ``to`` may exceed the real
        sequence length by one (terminal position), in which case the
        slice silently clamps to the end of the sequence.
        """
        seqs = self._seqs
        pieces = [seqs[sid][f - 1:t] for sid, f, t in parts]
        if self._seq_type is str:
            return "".join(pieces)
        out = []
        for piece in pieces:
            out.extend(piece)
        if self._seq_type is list or self._seq_type is None:
            return out
        try:
            return self._seq_type(out)
        except TypeError:
            return out

    def _path_parts(self, node: _NonRoot) -> list[tuple[int, int, int]]:
        """Labels of the path from the root to ``node``."""
        parts = []
        cur = node
        while not cur.is_root:
            to = cur.end
            if to == END:
                to = self._wlen(cur.seq_id)
            parts.append((cur.seq_id, cur.start, to))
            cur = cur.parent
        parts.reverse()
        return parts

    # ------------------------------------------------------------------
    # Constant-time LCA retrieval (Schieber & Vishkin)
    # ------------------------------------------------------------------
    def _prepare_lca(self) -> None:
        """Linear-time preprocessing for constant-time LCA retrieval."""
        if self._lca_ready:
            return

        # 1. Depth-first (preorder) numbering of the nodes.
        nodes: list[_Node] = [None]  # type: ignore[list-item]  # 1-indexed
        stack: list[_Node] = [self._root]
        while stack:
            node = stack.pop()
            node.dfs = len(nodes)
            nodes.append(node)
            if not node.is_leaf:
                stack.extend(node.children.values())
        n = len(nodes) - 1
        self._dfs_nodes = nodes
        self._leaves.sort(key=lambda leaf: leaf.dfs)

        # 2. I(v): the node of maximal height in v's subtree (a "run"
        # groups the nodes sharing the same I value). Children have
        # larger preorder numbers than their parent, so a reverse scan
        # is a bottom-up traversal.
        I = [0] * (n + 1)
        for dfs in range(n, 0, -1):
            node = nodes[dfs]
            if node.is_leaf:
                I[dfs] = dfs
                continue
            best = dfs
            best_h = height(dfs)
            for child in node.children.values():
                child_i = I[child.dfs]
                child_h = height(child_i)
                if child_h > best_h:
                    best_h = child_h
                    best = child_i
            I[dfs] = best

        # L: the leader (head) of each run, i.e. the node whose parent
        # does not belong to the same run.
        L = [0] * (n + 1)
        L[I[1]] = 1  # the root leads its own run
        for dfs in range(2, n + 1):
            node = nodes[dfs]
            if I[dfs] != I[node.parent.dfs]:
                L[I[dfs]] = dfs

        # 3. A(v): bitmap of the run heights of v's ancestors
        # (including v itself); parents come first in preorder.
        A = [0] * (n + 1)
        A[1] = 1 << (height(I[1]) - 1)
        for dfs in range(2, n + 1):
            A[dfs] = A[nodes[dfs].parent.dfs] | (1 << (height(I[dfs]) - 1))

        self._I, self._L, self._A = I, L, A
        self._lca_ready = True

    def _closest_on_run(self, x: int, j: int) -> int:
        """The closest node to ``x`` on the run of height ``j`` (x-bar)."""
        A = self._A
        ax = A[x]
        if height(ax) == j:
            return x
        # k: position of the left-most 1-bit of A(x) below position j.
        k = (ax & ((1 << (j - 1)) - 1)).bit_length()
        # I(w): bits of I(x) above position k, a 1-bit at position k.
        iw = ((self._I[x] >> k) << k) | (1 << (k - 1))
        w = self._L[iw]
        return self._dfs_nodes[w].parent.dfs

    def _lca(self, x: int, y: int) -> int:
        """Constant-time LCA of two nodes given by depth-first number."""
        I, A = self._I, self._A
        # 1. LCA b of I(x) and I(y) in the complete binary tree.
        b = cbt_lca(I[x], I[y])
        # 2. Smallest position j >= h(b) where both A(x) and A(y) have
        # a 1-bit: the height of the run of the actual LCA z.
        hb = height(b)
        common = (A[x] & A[y]) >> (hb - 1) << (hb - 1)
        j = height(common)
        # 3-5. Closest nodes to x and y on the run of z; the shallower
        # one (smaller preorder number) is z.
        xbar = self._closest_on_run(x, j)
        ybar = self._closest_on_run(y, j)
        return xbar if xbar < ybar else ybar

    # ------------------------------------------------------------------
    # Multiple common subsequence algorithm (Hui)
    # ------------------------------------------------------------------
    def _prepare_mcsa(self) -> None:
        """Linear-time preprocessing of C(v), the number of *distinct*
        sequence identifiers among the leaves of v's subtree."""
        if self._mcsa_ready:
            return
        self._prepare_lca()
        nodes = self._dfs_nodes
        n = len(nodes) - 1

        # h(w): number of times w is the LCA of consecutive same-id
        # leaves; this counts the "duplicate" suffixes below w.
        h_count = [0] * (n + 1)
        per_seq: list[list[int]] = [[] for _ in self._seqs]
        for leaf in self._leaves:  # leaves are in depth-first order
            per_seq[leaf.seq_id].append(leaf.dfs)
        lca = self._lca
        for leaf_list in per_seq:
            for a, b in zip(leaf_list, leaf_list[1:]):
                h_count[lca(a, b)] += 1

        # Bottom-up: S(v) total leaves below v, U(v) duplicate count,
        # C(v) = S(v) - U(v) distinct sequence ids below v.
        S = [0] * (n + 1)
        U = [0] * (n + 1)
        C = [0] * (n + 1)
        for dfs in range(n, 0, -1):
            node = nodes[dfs]
            if node.is_leaf:
                S[dfs] += 1
            U[dfs] += h_count[dfs]
            C[dfs] = S[dfs] - U[dfs]
            if dfs != 1:
                parent_dfs = node.parent.dfs
                S[parent_dfs] += S[dfs]
                U[parent_dfs] += U[dfs]
        self._C = C
        self._mcsa_ready = True

    def multiple_common_subsequence(self) -> CommonSubsequences[SeqT]:
        """Subsequences common to several sequences, grouped by frequency.

        Materializes every result; for large trees prefer
        :meth:`bulk_multiple_common_subsequence`.

        Returns:
            A :class:`CommonSubsequences` object indexing the common
            subsequences by their number of occurrences.

        Example:
            >>> tree = GeneralizedSuffixTree(["abcde", "abcde"])
            >>> result = tree.multiple_common_subsequence()
            >>> result.occurrences
            {2}
            >>> list(result.subsequences(2))  # longest first
            ['abcde', 'bcde', 'cde', 'de', 'e']
        """
        if not self._seqs:
            return CommonSubsequences(self, {}, self._version)
        self._prepare_mcsa()
        C = self._C
        nodes = self._dfs_nodes
        n = len(nodes) - 1
        # Path label lengths in one preorder pass (parents precede
        # children in depth-first numbering); the labels themselves are
        # materialized lazily by CommonSubsequences.
        depth = [0] * (n + 1)
        by_occ: dict[int, list[tuple[int, _NonRoot]]] = {}
        for dfs in range(2, n + 1):  # every node but the root
            node = nodes[dfs]
            depth[dfs] = depth[node.parent.dfs] + self._edge_len(node, None, 0)
            k = C[dfs]
            if k > 1:
                by_occ.setdefault(k, []).append((depth[dfs], node))
        for items in by_occ.values():
            items.sort(key=lambda item: item[0], reverse=True)
        return CommonSubsequences(self, by_occ, self._version)

    def bulk_multiple_common_subsequence(self) -> Iterator[tuple[int, SeqT]]:
        """Iterator over the subsequences common to several sequences.

        Yields:
            ``(frequency, subsequence)`` pairs, one per subsequence
            appearing in ``frequency`` > 1 distinct sequences.

        Raises:
            RuntimeError: If the tree is modified during iteration.

        Example:
            >>> tree = GeneralizedSuffixTree(["abcde", "abcde"])
            >>> sorted(tree.bulk_multiple_common_subsequence())
            [(2, 'abcde'), (2, 'bcde'), (2, 'cde'), (2, 'de'), (2, 'e')]
        """
        if not self._seqs:
            return
        self._prepare_mcsa()
        version = self._version
        C = self._C
        stack = [(child, ()) for child in self._root.children.values()
                 if C[child.dfs] > 1]
        while stack:
            if self._version != version:
                raise RuntimeError(
                    "generalized suffix tree modified during iteration")
            node, prefix = stack.pop()
            to = node.end
            if to == END:
                to = self._wlen(node.seq_id)
            parts = prefix + ((node.seq_id, node.start, to),)
            yield C[node.dfs], self._concat(parts)
            for child in node.children.values():
                if C[child.dfs] > 1:
                    stack.append((child, parts))


class CommonSubsequences(Generic[SeqT]):
    """Result of a multiple common subsequence computation.

    Indexes the subsequences occurring in more than one sequence of a
    generalized suffix tree by their number of occurrences (counted as
    the number of *distinct* sequences containing them).
    """

    def __init__(self, tree: GeneralizedSuffixTree[SeqT],
                 by_occ: dict[int, list[tuple[int, _NonRoot]]],
                 version: int) -> None:
        self._tree = tree
        # occurrence count -> list of (length, node), longest first;
        # labels are materialized lazily from the node
        self._by_occ = by_occ
        # tree version this result was computed from
        self._version = version

    @property
    def occurrences(self) -> set[int]:
        """Set of observed occurrence counts (between 2 and the number
        of sequences in the generalized suffix tree)."""
        return set(self._by_occ)

    def subsequences(self, occ: int) -> Iterator[SeqT]:
        """Iterator over the subsequences appearing in exactly ``occ``
        distinct sequences, longest first.

        Raises:
            RuntimeError: If the tree was modified after this result
                was computed.
        """
        tree = self._tree
        for _length, node in self._by_occ.get(occ, ()):
            if tree._version != self._version:
                raise RuntimeError(
                    "generalized suffix tree modified after this result "
                    "was computed")
            yield tree._concat(tree._path_parts(node))

    def count(self, occ: int) -> int:
        """Number of subsequences appearing in exactly ``occ`` sequences."""
        return len(self._by_occ.get(occ, ()))

    #: Alias of :meth:`count`, kept for gstlib (Scala) familiarity.
    nb = count

    def __repr__(self) -> str:
        return f"<{type(self).__name__}: occurrences={sorted(self._by_occ)!r}>"

    def longest(self, occ: int) -> int:
        """Length of the longest subsequence appearing in exactly
        ``occ`` sequences (0 when there is none)."""
        items = self._by_occ.get(occ)
        return items[0][0] if items else 0

    def __iter__(self) -> Iterator[tuple[int, SeqT]]:
        """Iterator over ``(occurrence_count, subsequence)`` pairs."""
        for occ in self._by_occ:
            for subsequence in self.subsequences(occ):
                yield occ, subsequence


class SuffixTree(Generic[SeqT]):
    """Suffix tree of a single sequence.

    Example:
        >>> stree = SuffixTree("String to be searched")
        >>> stree.find("to be")
        [7]
        >>> "searched" in stree
        True
    """

    def __init__(self, sequence: SeqT) -> None:
        """Build the suffix tree of ``sequence`` (may be empty)."""
        self._gst: GeneralizedSuffixTree[SeqT] = GeneralizedSuffixTree()
        self._sequence = sequence
        if len(sequence) > 0:
            self._gst.add(sequence)

    @property
    def sequence(self) -> SeqT:
        """The sequence from which this suffix tree was built."""
        return self._sequence

    def suffixes(self) -> Iterator[SeqT]:
        """Iterator over the suffixes of the sequence."""
        return self._gst.suffixes()

    def find(self, pattern: Sequence) -> list[int]:
        """0-based starting positions of ``pattern`` in the sequence."""
        return [pos for _sid, pos in self._gst.find(pattern)]

    def contains(self, pattern: Sequence) -> bool:
        """True when ``pattern`` occurs in the sequence.

        Also available as the ``in`` operator.
        """
        return self._gst.contains(pattern)

    __contains__ = contains

    def __repr__(self) -> str:
        return (f"<{type(self).__name__}: sequence of length "
                f"{len(self._sequence)}>")


def longest_subsequence(seq1: SeqT, seq2: SeqT) -> SeqT | None:
    """Longest contiguous subsequence common to two sequences.

    Args:
        seq1: First sequence.
        seq2: Second sequence.

    Returns:
        A longest common contiguous subsequence, or ``None`` when the
        sequences have no item in common.

    Example:
        >>> longest_subsequence("abcd", "cdefgh")
        'cd'
        >>> longest_subsequence("abcd", "efgh") is None
        True
    """
    tree: GeneralizedSuffixTree[SeqT] = GeneralizedSuffixTree()
    tree.add(seq1)
    tree.add(seq2)
    for subsequence in tree.multiple_common_subsequence().subsequences(2):
        return subsequence
    return None
