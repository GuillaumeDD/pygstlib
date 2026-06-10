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

Sequences may be ``str``, ``list``, ``tuple`` or any sliceable sequence
of hashable items. Results (suffixes, common subsequences, ...) are
returned with the same type as the inserted sequences whenever possible.

Indexing conventions, kept identical to the original implementation:
edge labels are stored as 1-based inclusive ``(start, end)`` positions
into a stored sequence; ``end == END`` (-1) denotes an open edge running
to the (growing) end of the sequence. All positions exposed through the
public API are 0-based.
"""

from ._bits import height, cbt_lca

END = -1


class _Terminal:
    """Unique end-of-sequence symbol.

    One instance is appended (virtually) to each inserted sequence so
    that every suffix ends at a leaf. Instances compare and hash by
    identity, so they can never be equal to a user-provided item nor to
    the terminal of another sequence.
    """

    __slots__ = ("seq_id",)

    def __init__(self, seq_id):
        self.seq_id = seq_id

    def __repr__(self):
        return "$%d" % self.seq_id


class _Root:
    __slots__ = ("children", "dfs")
    is_root = True
    is_leaf = False
    parent = None
    suffix_link = None

    def __init__(self):
        self.children = {}
        self.dfs = 0


class _Internal:
    __slots__ = ("parent", "children", "seq_id", "start", "end",
                 "suffix_link", "dfs")
    is_root = False
    is_leaf = False

    def __init__(self, parent, seq_id, start, end):
        self.parent = parent
        self.children = {}
        self.seq_id = seq_id
        self.start = start
        self.end = end
        self.suffix_link = None
        self.dfs = 0


class _Leaf:
    """Leaf node; ``n`` is the 1-based start position of its suffix."""

    __slots__ = ("parent", "seq_id", "start", "n", "dfs")
    is_root = False
    is_leaf = True
    suffix_link = None
    end = END

    def __init__(self, parent, seq_id, start, n):
        self.parent = parent
        self.seq_id = seq_id
        self.start = start
        self.n = n
        self.dfs = 0


def _subtree_leaves(node):
    out = []
    stack = [node]
    while stack:
        cur = stack.pop()
        if cur.is_leaf:
            out.append(cur)
        else:
            stack.extend(cur.children.values())
    return out


class GeneralizedSuffixTree:
    """A generalized suffix tree over several sequences of hashable items.

    >>> tree = GeneralizedSuffixTree(["ABCDEF", "CDE"])
    >>> tree.find("CD")
    [(1, 0), (0, 2)]
    """

    def __init__(self, sequences=()):
        if isinstance(sequences, str):
            raise TypeError(
                "expected an iterable of sequences, got a single string; "
                "use GeneralizedSuffixTree([%r])" % sequences)
        self._root = _Root()
        self._seqs = []
        self._terminals = []
        self._leaves = []
        self._seq_type = None
        # Constant-time LCA retrieval structures (Schieber & Vishkin)
        self._lca_ready = False
        self._dfs_nodes = None  # node by depth-first number (index 0 unused)
        self._I = None          # dfs -> dfs of max-height node in subtree
        self._L = None          # run identifier -> dfs of the run leader
        self._A = None          # dfs -> bitmap of ancestor run heights
        # Multiple common subsequence structures (Hui)
        self._mcsa_ready = False
        self._C = None          # dfs -> number of distinct sequence ids below
        for sequence in sequences:
            self.add(sequence)

    # ------------------------------------------------------------------
    # Sequence storage
    # ------------------------------------------------------------------
    def _witem(self, seq_id, idx):
        """0-based item of the terminal-extended ("wrapped") sequence."""
        seq = self._seqs[seq_id]
        return seq[idx] if idx < len(seq) else self._terminals[seq_id]

    def _wlen(self, seq_id):
        """Length of a stored sequence including its terminal symbol."""
        return len(self._seqs[seq_id]) + 1

    def _edge_len(self, node, current_id, current_end):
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

    def _start_key(self, node):
        """First item of the edge label leading to ``node``."""
        return self._witem(node.seq_id, node.start - 1)

    # ------------------------------------------------------------------
    # Tree walks
    # ------------------------------------------------------------------
    def _walk_down_until_unmatch(self, s_seq, s_term, start_index, end_index,
                                 current_id, current_end):
        """Walk down from the root following ``s`` until a mismatch.

        ``s`` is ``s_seq`` virtually extended with ``s_term`` (may be
        ``None`` when searching a plain pattern); ``start_index`` and
        ``end_index`` are 0-based inclusive bounds of the search.

        Returns ``None`` when not even the first item matches, else a
        triple ``(node, n_items_left, gap)`` where ``n_items_left`` is
        the number of unmatched items left in ``s`` and ``gap`` the
        number of edge items left to reach ``node`` (0 means the match
        ends exactly at ``node``).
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

    def _walk_down(self, node, y_seq_id, start_index, end_index,
                   current_id, current_end):
        """Skip/count walk from ``node`` following a stored sequence.

        The path is known to exist in the tree, so only the first item
        of each edge is compared; edges are then skipped in constant
        time. Returns ``(node, gap)``.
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
    def add(self, sequence):
        """Insert a sequence; returns ``self`` so calls can be chained."""
        if len(sequence) == 0:
            return self
        if self._seq_type is None:
            self._seq_type = type(sequence)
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
        last_extension = starting_node
        last_extension_gap = starting_gap

        # Node at (exact_match) or below (not exact_match) S[j-1..i],
        # together with a copy of the label of the edge leading to it
        # taken at extension j-1 (the node label may be mutated later).
        active_node = last_extension
        exact_match = True
        anl_sid = active_node.seq_id
        anl_from = active_node.start
        anl_to = active_node.end

        # Internal node created by extension j-1 (rule 2), if any: it
        # still needs a suffix link to the node found by extension j.
        w = None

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
                # Follow the path S[j..i] from the root, naively.
                if j == i + 1:
                    # extension i+1 inserts the single item S(i+1)
                    return root, 0
                res = self._walk_down_until_unmatch(
                    sequence, terminal, j - 1, i - 1, seq_id, i)
                if res is None or res[1] > 0:
                    raise AssertionError(
                        "unable to find the path S[%d..%d] in the tree"
                        % (j, i))
                return res[0], res[2]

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

    def clear(self):
        """Remove every sequence from the tree."""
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
    def __len__(self):
        """Number of sequences in the tree."""
        return len(self._seqs)

    def size(self):
        """Number of sequences in the tree."""
        return len(self._seqs)

    def get_sequence(self, seq_id):
        """Retrieve a sequence by its ID (insertion order, from 0)."""
        return self._seqs[seq_id]

    def full_sequences(self):
        """Iterator over the sequences of the tree."""
        return iter(self._seqs)

    def n_suffixes(self):
        """Number of (non-empty) suffixes in the tree."""
        return len(self._leaves) - len(self._seqs)

    def find(self, pattern):
        """Occurrences of ``pattern`` as a list of ``(seq_id, position)``.

        Positions are 0-based starting indexes.
        """
        if not self._seqs or len(pattern) == 0:
            return []
        res = self._walk_down_until_unmatch(pattern, None, 0,
                                            len(pattern) - 1, None, 0)
        if res is None or res[1] > 0:
            return []
        return [(leaf.seq_id, leaf.n - 1) for leaf in _subtree_leaves(res[0])]

    def contains(self, pattern):
        """True when ``pattern`` occurs in one of the sequences."""
        if not self._seqs or len(pattern) == 0:
            return False
        res = self._walk_down_until_unmatch(pattern, None, 0,
                                            len(pattern) - 1, None, 0)
        return res is not None and res[1] == 0

    __contains__ = contains

    def find_longest_common_subsequences(self, pattern):
        """Longest common subsequences between ``pattern`` and the tree.

        Returns a list of triples ``(start, end, positions)`` where
        ``pattern[start:end]`` is a longest subsequence occurring in the
        tree and ``positions`` is the set of ``(seq_id, position)`` of
        its occurrences.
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

    def suffixes(self):
        """Iterator over the (non-empty) suffixes of the tree."""
        seqs = self._seqs
        for leaf in self._leaves:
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
    def _concat(self, parts):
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

    def _path_parts(self, node):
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
    def _prepare_lca(self):
        """Linear-time preprocessing for constant-time LCA retrieval."""
        if self._lca_ready:
            return

        # 1. Depth-first (preorder) numbering of the nodes.
        nodes = [None]  # 1-indexed
        stack = [self._root]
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

    def _closest_on_run(self, x, j):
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

    def _lca(self, x, y):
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
    def _prepare_mcsa(self):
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
        per_seq = [[] for _ in self._seqs]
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

    def multiple_common_subsequence(self):
        """Subsequences common to several sequences, grouped by frequency.

        Materializes every result; for large trees prefer
        :meth:`bulk_multiple_common_subsequence`.
        """
        if not self._seqs:
            return CommonSubsequences(self, {})
        self._prepare_mcsa()
        C = self._C
        nodes = self._dfs_nodes
        by_occ = {}
        for dfs in range(2, len(nodes)):  # every node but the root
            k = C[dfs]
            if k > 1:
                parts = self._path_parts(nodes[dfs])
                length = sum(t - f + 1 for _, f, t in parts)
                by_occ.setdefault(k, []).append((length, parts))
        for items in by_occ.values():
            items.sort(key=lambda item: item[0], reverse=True)
        return CommonSubsequences(self, by_occ)

    def bulk_multiple_common_subsequence(self):
        """Iterator over ``(frequency, subsequence)`` pairs for every
        subsequence appearing in ``frequency`` > 1 distinct sequences."""
        if not self._seqs:
            return
        self._prepare_mcsa()
        C = self._C
        stack = [(child, ()) for child in self._root.children.values()
                 if C[child.dfs] > 1]
        while stack:
            node, prefix = stack.pop()
            to = node.end
            if to == END:
                to = self._wlen(node.seq_id)
            parts = prefix + ((node.seq_id, node.start, to),)
            yield C[node.dfs], self._concat(parts)
            for child in node.children.values():
                if C[child.dfs] > 1:
                    stack.append((child, parts))


class CommonSubsequences:
    """Result of a multiple common subsequence computation."""

    def __init__(self, tree, by_occ):
        self._tree = tree
        # occurrence count -> list of (length, parts), longest first
        self._by_occ = by_occ

    @property
    def occurrences(self):
        """Set of observed occurrence counts (between 2 and the number
        of sequences in the tree)."""
        return set(self._by_occ)

    def subsequences(self, occ):
        """Iterator over the subsequences appearing in exactly ``occ``
        distinct sequences, longest first."""
        for _length, parts in self._by_occ.get(occ, ()):
            yield self._tree._concat(parts)

    def nb(self, occ):
        """Number of subsequences appearing in exactly ``occ`` sequences."""
        return len(self._by_occ.get(occ, ()))

    def longest(self, occ):
        """Length of the longest subsequence appearing in exactly
        ``occ`` sequences (0 when there is none)."""
        items = self._by_occ.get(occ)
        return items[0][0] if items else 0

    def __iter__(self):
        """Iterator over ``(occurrence_count, subsequence)`` pairs."""
        for occ in self._by_occ:
            for subsequence in self.subsequences(occ):
                yield occ, subsequence


class SuffixTree:
    """Suffix tree of a single sequence.

    >>> tree = SuffixTree("String to be searched")
    >>> tree.find("to be")
    [7]
    """

    def __init__(self, sequence):
        self._gst = GeneralizedSuffixTree()
        self._sequence = sequence
        if len(sequence) > 0:
            self._gst.add(sequence)

    @property
    def sequence(self):
        """The sequence from which this suffix tree was built."""
        return self._sequence

    def suffixes(self):
        """Iterator over the suffixes of the sequence."""
        return self._gst.suffixes()

    def find(self, pattern):
        """0-based starting positions of ``pattern`` in the sequence."""
        return [pos for _sid, pos in self._gst.find(pattern)]

    def contains(self, pattern):
        """True when ``pattern`` occurs in the sequence."""
        return self._gst.contains(pattern)

    __contains__ = contains


def longest_subsequence(seq1, seq2):
    """Longest contiguous subsequence common to ``seq1`` and ``seq2``,
    or ``None`` when the sequences have no item in common."""
    tree = GeneralizedSuffixTree()
    tree.add(seq1)
    tree.add(seq2)
    for subsequence in tree.multiple_common_subsequence().subsequences(2):
        return subsequence
    return None
