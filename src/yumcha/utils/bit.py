"""Bitwise manipulation and iteration utilities.

Provides functions for efficient operations on integer bitmasks using algorithms
such as Brian Kernighan's bit-counting method.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator


def iterate_bits(mask: int, *, reverse: bool = False) -> Iterator[int]:
    """Iterate over set bit (`1`) positions in a non-negative integer mask.

    When `reverse` is `False`, repeatedly isolates the lowest set bit with
    `mask & -mask` and clears it with `mask &= mask - 1`. When `reverse` is
    `True`, yields the highest set bit index first and clears it via XOR.

    Args:
        mask: Non-negative integer bitmask whose set bit indexes are yielded.
        reverse: If `True`, iterate from the most significant set bit down to
            the least significant set bit. Defaults to `False`.

    Yields:
        Zero-based bit index of each set bit in `mask`.

    Raises:
        ValueError: If `mask` is negative.
    """
    if mask < 0:
        raise ValueError("mask must be non-negative")

    if not reverse:
        while mask:
            lowest_bit = mask & -mask
            yield lowest_bit.bit_length() - 1
            mask &= mask - 1
    else:
        while mask:
            highest_bit_length = mask.bit_length() - 1
            yield highest_bit_length
            mask ^= 1 << highest_bit_length


def iterate_bits_with_values(
    mask: int,
    *,
    reverse: bool = False,
) -> Iterator[tuple[int, int]]:
    """Iterate over set bit (`1`) positions and their isolated bit values.

    When `reverse` is `False`, yields from lowest set bit to highest using
    `mask & -mask` and `mask &= mask - 1`. When `reverse` is `True`, yields
    from highest set bit to lowest and clears each bit via XOR.

    Args:
        mask: Non-negative integer bitmask whose set bits are yielded.
        reverse: If `True`, iterate from the most significant set bit down to
            the least significant set bit. Defaults to `False`.

    Yields:
        Pairs of `(bit_index, bit_value)` where `bit_index` is zero-based and
        `bit_value` equals `1 << bit_index`.

    Raises:
        ValueError: If `mask` is negative.
    """
    if mask < 0:
        raise ValueError("mask must be non-negative")

    if not reverse:
        while mask:
            lowest_bit = mask & -mask
            yield lowest_bit.bit_length() - 1, lowest_bit
            mask &= mask - 1
    else:
        while mask:
            highest_bit_idx = mask.bit_length() - 1
            highest_bit_val = 1 << highest_bit_idx
            yield highest_bit_idx, highest_bit_val
            mask ^= highest_bit_val
