"""pygstlib: generalized suffix tree library.

Python port of gstlib (https://github.com/GuillaumeDD/gstlib).
"""

from importlib.metadata import PackageNotFoundError, version

from .gst import (
    CommonSubsequences,
    GeneralizedSuffixTree,
    SuffixTree,
    longest_subsequence,
)

try:
    __version__ = version("pygstlib")
except PackageNotFoundError:  # running from a source tree without install
    __version__ = "0+unknown"

__all__ = [
    "CommonSubsequences",
    "GeneralizedSuffixTree",
    "SuffixTree",
    "longest_subsequence",
]
