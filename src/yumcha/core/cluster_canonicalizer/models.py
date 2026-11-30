"""Data models for Unicode grapheme cluster canonicalization keys."""

from typing import NamedTuple


class ClusterKey(NamedTuple):
    """Order-invariant key representing a base character and its combining marks.

    Attributes:
        base: Base character of the grapheme cluster.
        marks: Tuple of combining characters associated with `base`.
    """

    base: str
    marks: tuple[str, ...]
