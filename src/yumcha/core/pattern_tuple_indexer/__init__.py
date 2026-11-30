"""Bitmask-accelerated indexing and querying for pattern tuples."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...domain.primitives.pattern import Pattern


class PatternTupleIndexer:
    """Bitwise indexer for querying collections of fixed-length pattern tuples.

    Precomputes per-slot bitmasks for concrete string patterns and `...`
    wildcards so queries can filter matching tuple indexes via bitwise AND.
    """

    def __init__(self, pattern_tuples: Sequence[Sequence[Pattern]]) -> None:
        """Initialize a `PatternTupleIndexer` from a sequence of pattern tuples.

        Args:
            pattern_tuples: Sequence of pattern tuples to index. Every non-empty
                sequence must share the same slot length.

        Raises:
            ValueError: If any pattern tuple has a length different from the
                first tuple's slot length.
        """
        try:
            slot_length = len(next(iter(pattern_tuples)))
        except StopIteration:
            slot_length = 0

        ellipsis_masks: list[int] = [0] * slot_length
        str_mask_maps: list[dict[str, int]] = [
            defaultdict(int) for _ in range(slot_length)
        ]

        for idx, pattern_tuple in enumerate(pattern_tuples):
            if (pattern_tuple_length := len(pattern_tuple)) != slot_length:
                raise ValueError(
                    f"expected pattern tuple length to be {slot_length}, "
                    + f"got {pattern_tuple_length}"
                )

            bit = 1 << idx

            for slot, pattern in enumerate(pattern_tuple):
                if pattern is ...:
                    ellipsis_masks[slot] |= bit
                else:
                    str_mask_maps[slot][pattern] |= bit

        self._slot_length: int = slot_length
        self._full_mask: int = (1 << len(pattern_tuples)) - 1
        self._ellipsis_masks: list[int] = ellipsis_masks
        self._str_mask_maps: list[dict[str, int]] = str_mask_maps

    def query(
        self,
        pattern_tuple: Sequence[Pattern],
    ) -> int:
        """Return a bitmask of indexed tuple positions matching `pattern_tuple`.

        Args:
            pattern_tuple: Query pattern sequence matching `self._slot_length`.

        Returns:
            Integer bitmask where bit `i` is set if `pattern_tuples[i]`
            matches every slot in `pattern_tuple`, or `0` when no tuples are
            indexed or no matches exist.

        Raises:
            ValueError: If `len(pattern_tuple)` does not match
                `self._slot_length` for a non-empty indexer.
        """
        if (slot_length := self._slot_length) == 0:
            return 0

        if (pattern_tuple_length := len(pattern_tuple)) != slot_length:
            raise ValueError(
                f"expected pattern tuple length to be {slot_length}, "
                + f"got {pattern_tuple_length}"
            )

        ellipsis_masks = self._ellipsis_masks
        str_mask_maps = self._str_mask_maps

        mask = self._full_mask

        for slot, pattern in enumerate(pattern_tuple):
            if pattern is ...:
                continue

            mask &= str_mask_maps[slot][pattern] | ellipsis_masks[slot]

            if mask == 0:
                return 0

        return mask
