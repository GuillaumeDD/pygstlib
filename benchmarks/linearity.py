#!/usr/bin/env python3
"""Linearity benchmarks for pygstlib.

Port of the gstlib scalameter benchmarks:

- default (characters): builds a suffix tree from the characters of a
  text file and solves the multiple common subsequence problem
  (GeneralizedSuffixTreeBuilderLinearityBenchmark);
- ``--tokens``: builds a suffix tree from the whitespace-separated
  tokens of a text file (TokenSequenceLinearityBenchmark).

For each input file the size and the measured time are printed, along
with the throughput (size/time): a roughly constant throughput across
growing input sizes indicates a linear-time implementation. A least
squares fit of time against size is reported at the end.

Files to benchmark the code come from the repository
schmidda/ukkonen-suffixtree.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pygstlib import GeneralizedSuffixTree  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"

FILENAMES = [
    "pg21782A.txt", "pg21782B.txt", "pg21782C.txt", "pg21782D.txt",
    "pg21782E.txt", "pg21782F.txt", "pg21782G.txt",
    "pg0766A.txt", "pg0766B.txt",
    "pg0766C.txt",
    "pg0766D.txt",
]
# The two largest files take a while in pure Python; skip them unless --all.
DEFAULT_SKIP = {"pg0766C.txt", "pg0766D.txt"}


def measure(fn, warmup, runs):
    """Best wall-clock time of ``runs`` executions of ``fn``."""
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return min(times)


def char_benchmark(content):
    """Build a suffix tree of characters and solve the MCSP."""
    n_suffixes = len(content)

    def run():
        stree = GeneralizedSuffixTree()
        stree.add(content)
        assert stree.n_suffixes() == n_suffixes
        stree.multiple_common_subsequence()

    return run


def token_benchmark(tokens):
    """Build a suffix tree of tokens."""

    def run():
        stree = GeneralizedSuffixTree()
        stree.add(tokens)

    return run


def least_squares_fit(xs, ys):
    """Linear fit ``y = a*x + b``; returns (a, b, r2)."""
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    syy = sum((y - mean_y) ** 2 for y in ys)
    a = sxy / sxx
    b = mean_y - a * mean_x
    r2 = (sxy * sxy) / (sxx * syy) if syy else 1.0
    return a, b, r2


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tokens", action="store_true",
                        help="benchmark token sequences (build only) instead "
                             "of character sequences (build + MCSP)")
    parser.add_argument("--all", action="store_true",
                        help="include the largest input files")
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()

    filenames = [f for f in FILENAMES if args.all or f not in DEFAULT_SKIP]

    sizes = []
    times = []
    unit = "Tokens" if args.tokens else "Bytes"
    print(f"{unit}\tTime (s)\t{unit}/s")
    for filename in filenames:
        text = (DATA_DIR / filename).read_text(encoding="utf-8",
                                               errors="replace")
        if args.tokens:
            tokens = "".join(text.splitlines()).split()
            size = len(tokens)
            run = token_benchmark(tokens)
        else:
            content = "\n".join(text.splitlines())
            size = len(content.encode("utf-8"))
            run = char_benchmark(content)

        elapsed = measure(run, args.warmup, args.runs)
        sizes.append(size)
        times.append(elapsed)
        print(f"{size}\t{elapsed:.4f}\t{size / elapsed:,.0f}", flush=True)

    if len(sizes) > 2:
        a, b, r2 = least_squares_fit(sizes, times)
        print(f"\nLinear fit: time = {a:.3e} * size + {b:.3e} (r^2 = {r2:.4f})")
        print("r^2 close to 1 indicates the implementation scales linearly.")


if __name__ == "__main__":
    main()
