"""Collection utilities for freezing sequences of set-like objects."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet


def freeze_sets[T](
    sets: Sequence[AbstractSet[T]],
) -> tuple[frozenset[T], ...]:
    """Convert a sequence of set-like objects into a tuple of `frozenset`s.

    Args:
        sets: Sequence of set-like collections to freeze in order.

    Returns:
        Tuple of immutable `frozenset` instances corresponding to each element
        in `sets`.
    """
    return tuple(frozenset(set_) for set_ in sets)
