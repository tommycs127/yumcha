"""Partition inversion helpers for mapping slot index sets to target indexes."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet


def get_inverted_partitions(partitions: Sequence[AbstractSet[int]]) -> list[set[int]]:
    """Invert a sequence of slot-indexed non-negative integer sets.

    Maps each non-negative target index `idx` to the set of source `slot`
    indexes whose partition contains `idx`.

    Args:
        partitions: Non-empty sequence of non-empty sets of non-negative
            integers, indexed by source slot.

    Returns:
        List of sets where index `i` holds all source slot indexes that
        included `i` in their partition.

    Raises:
        ValueError: If `partitions` is empty, any slot partition is empty, or
            any partition entry is a negative integer.
        TypeError: If any partition entry is not an `int` (excluding `bool`).
    """
    if not partitions:
        raise ValueError("empty sequence of integer")

    inverse: list[set[int]] = []

    for slot, partition in enumerate(partitions):
        if not partition:
            raise ValueError(f"empty set of integer at slot {slot}")

        for idx in partition:
            if type(idx) is not int:
                raise TypeError(
                    "expected a non-negative integer, "
                    + f"got {type(idx).__name__!r} at slot {slot}"
                )

            if idx < 0:
                raise ValueError(
                    f"expected a non-negative integer, got {idx!r} at slot {slot}"
                )

            if idx >= len(inverse):
                inverse.extend(set() for _ in range(idx - len(inverse) + 1))

            inverse[idx].add(slot)

    return inverse
