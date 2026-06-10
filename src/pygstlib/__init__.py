"""pygstlib: generalized suffix tree library.

Python port of gstlib (https://github.com/GuillaumeDD/gstlib).
"""

from .gst import (
    CommonSubsequences,
    GeneralizedSuffixTree,
    SuffixTree,
    longest_subsequence,
)

__version__ = "0.1.0"

__all__ = [
    "CommonSubsequences",
    "GeneralizedSuffixTree",
    "SuffixTree",
    "longest_subsequence",
]
