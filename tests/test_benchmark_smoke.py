"""Smoke test for the benchmark tooling (smallest input file only)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "benchmarks"))

from linearity import (  # noqa: E402
    DATA_DIR,
    char_benchmark,
    least_squares_fit,
    measure,
    token_benchmark,
)


def test_char_benchmark_runs():
    text = (DATA_DIR / "pg21782A.txt").read_text(encoding="utf-8",
                                                 errors="replace")
    content = "\n".join(text.splitlines())
    elapsed = measure(char_benchmark(content), warmup=0, runs=1)
    assert elapsed > 0


def test_token_benchmark_runs():
    text = (DATA_DIR / "pg21782A.txt").read_text(encoding="utf-8",
                                                 errors="replace")
    tokens = "".join(text.splitlines()).split()
    elapsed = measure(token_benchmark(tokens), warmup=0, runs=1)
    assert elapsed > 0


def test_least_squares_fit():
    # perfectly linear data fits exactly
    xs = [1.0, 2.0, 3.0, 4.0]
    ys = [2.0, 4.0, 6.0, 8.0]
    a, b, r2 = least_squares_fit(xs, ys)
    assert abs(a - 2.0) < 1e-12
    assert abs(b) < 1e-12
    assert abs(r2 - 1.0) < 1e-12
