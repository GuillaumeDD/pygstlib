# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-06-10

Initial release: Python port of [gstlib](https://github.com/GuillaumeDD/gstlib)
0.1.3 (Scala), under the MIT license.

### Added

- `GeneralizedSuffixTree`: generalized suffix tree over sequences of
  hashable items (`str`, `list`, `tuple`, ...), built with Ukkonen's
  algorithm; supports incremental insertion (`add`) interleaved with
  queries.
- Queries: `find`, `contains`/`in`, `find_longest_common_subsequences`,
  `suffixes`, `full_sequences`, `n_suffixes`, `get_sequence`.
- Multiple common substring problem (Lucas Hui's linear-time algorithm,
  on top of constant-time LCA retrieval per Schieber & Vishkin):
  `multiple_common_subsequence` (materialized, via `CommonSubsequences`)
  and `bulk_multiple_common_subsequence` (iterator).
- `SuffixTree`: single-sequence convenience wrapper.
- `longest_subsequence`: longest contiguous subsequence common to two
  sequences.
- Type hints throughout and a `py.typed` marker (PEP 561).
- Test suite ported from gstlib, extended with randomized cross-checks
  against naive reference implementations; docstring examples run as
  doctests.
- Linearity benchmarks (`benchmarks/linearity.py`) ported from the
  gstlib scalameter benchmarks, plus a Jupyter notebook
  (`benchmarks/linearity_analysis.ipynb`) with regression analysis.
