"""Bitmask-accelerated sequence container for strings and ellipses.

This module provides data structures to optimize fixed-length pattern matching,
alignment, merging, set-like intersections, and filtering via bitwise integer masks.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from types import EllipsisType
from typing import TYPE_CHECKING, Literal, cast, overload, override

from ...utils.bit import iterate_bits, iterate_bits_with_values
from .pattern import Pattern

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from collections.abc import Set as AbstractSet
    from typing import TypeGuard

type NormForm = Literal["NFC", "NFD", "NFKC", "NFKD"] | None
"""Unicode normalization forms supported by `unicodedata.normalize` or `None` to disable."""


ELLIPSIS_STR = "..."
_MAX_CACHED_LEN = 16
_WILDCARDS_CACHE: tuple[EllipsisType, ...] = (...,) * _MAX_CACHED_LEN


def _get_wildcard_tuple(length: int) -> tuple[EllipsisType, ...]:
    """Retrieves or creates a tuple composed entirely of `Ellipsis` wildcards.

    Uses a pre-allocated cache for lengths up to `_MAX_CACHED_LEN` (16)
    to avoid unnecessary tuple allocations.

    Args:
        length: The desired number of wildcard (`...`) slots.

    Returns:
        A tuple of `Ellipsis` objects with the specified length.
    """
    if length <= _MAX_CACHED_LEN:
        return _WILDCARDS_CACHE[:length]
    return (...,) * length


class PatternTuple(Sequence[Pattern]):
    """A bitmask-accelerated immutable sequence container for characters/patterns and wildcards.

    `PatternTuple` tracks populated string slots versus empty wildcard (`Ellipsis`)
    slots using integer bitmasks (`mask`). This structure optimizes fast matching,
    merging, filtering, and intersection operations across fixed-length pattern sequences.

    Attributes:
        mask (int): A bitmask integer where bit `i` is set (1) if slot `i`
            contains a concrete string value rather than an ellipsis.
        weight (int): The Hamming weight or bit count of `mask`.
        full_mask (int): A precomputed bitmask representing total mask
            where all slots up to length `len(self)` are set to 1.
    """

    __slots__: tuple[str, ...] = ("_data", "full_mask", "mask", "weight")

    _data: tuple[Pattern, ...]
    mask: int
    weight: int
    full_mask: int

    def __init__(self, iterable: Iterable[Pattern]) -> None:
        """Initializes a PatternTuple from an iterable of strings or Ellipsis wildcards.

        Strings are automatically normalized using NFD (Canonical Decomposition).

        Args:
            iterable: An iterable containing string elements or `...` (Ellipsis).
                String `"..."` will be interpreted as Ellipsis.
                Can also be an existing `PatternTuple` instance for fast shallow copying.

        Raises:
            TypeError: If any item in `iterable` is neither a `str` nor `Ellipsis`.
        """
        if type(iterable) is PatternTuple:
            self._data = iterable._data
            self.mask = iterable.mask
            self.weight = iterable.weight
            self.full_mask = iterable.full_mask
            return

        items: list[Pattern] = []
        mask = 0

        for idx, item in enumerate(iterable):
            if item is ... or item == ELLIPSIS_STR:
                items.append(...)
            elif type(item) is str:
                items.append(unicodedata.normalize("NFD", item))
                mask |= 1 << idx
            else:
                raise TypeError(f"expected str or ellipsis, got {type(item).__name__}")

        items_as_tuple = tuple(items)

        self._data = items_as_tuple
        self.mask = mask
        self.weight = mask.bit_count()
        self.full_mask = (1 << len(items_as_tuple)) - 1

    @override
    def __len__(self) -> int:
        """Returns the total number of slots, including wildcards."""
        return len(self._data)

    @overload
    def __getitem__(self, index: int) -> Pattern: ...

    @overload
    def __getitem__(self, index: slice) -> PatternTuple: ...

    @override
    def __getitem__(self, index: int | slice) -> Pattern | PatternTuple:
        """Retrieves an item by integer index or a sub-sequence slice as a new PatternTuple.

        Args:
            index: An integer index or a `slice` object.

        Returns:
            The pattern/wildcard element at the index, or a sliced `PatternTuple` instance.
        """
        if type(index) is slice:
            result = self._data[index]

            mask = self.mask
            _data = self._data

            data_len = len(_data)
            start, stop, step = index.indices(data_len)

            if (slice_len := len(result)) == 0:
                return PatternTuple.wildcards(0)

            if step == 1:
                instance = object.__new__(PatternTuple)
                instance._data = result
                instance.mask = (mask >> start) & ((1 << slice_len) - 1)
                instance.weight = instance.mask.bit_count()
                instance.full_mask = (1 << slice_len) - 1
                return instance

            old_mask = mask
            new_mask = 0

            for destination_idx, source_idx in enumerate(range(start, stop, step)):
                if (old_mask >> source_idx) & 1:
                    new_mask |= 1 << destination_idx

            instance = object.__new__(PatternTuple)
            instance._data = result
            instance.mask = new_mask
            instance.weight = new_mask.bit_count()
            instance.full_mask = (1 << slice_len) - 1
            return instance

        return self._data[index]

    @override
    def __iter__(self) -> Iterator[Pattern]:
        """Returns an iterator over the pattern components."""
        return iter(self._data)

    @override
    def __contains__(self, value: object) -> bool:
        """Checks whether a given pattern element or wildcard is present in the sequence."""
        return value in self._data

    @override
    def __eq__(self, other: object) -> bool:
        """Checks equality against another PatternTuple or standard sequence."""
        if type(other) is PatternTuple:
            return self._data == other._data
        return False

    @override
    def __hash__(self) -> int:
        """Computes a hash based on the tuple data."""
        return hash(self._data)

    @override
    def __repr__(self) -> str:
        """Returns a string representation suitable for debugging."""
        return f"PatternTuple({self._data})"

    def __sub__(self, other: Iterable[Pattern]) -> PatternTuple:
        """Operator overload for difference (`a - b`)."""
        return self.difference(other)

    def __and__(self, other: Iterable[Pattern]) -> PatternTuple:
        """Operator overload for intersection (`a & b`)."""
        return self.intersection(other)

    def to_string(
        self,
        ignore_ellipsis: bool = False,
        form: NormForm | None = "NFC",
    ) -> str:
        """Converts the sequence elements into a single joined Unicode string.

        Args:
            ignore_ellipsis: If `True`, skips wildcard slots (`...`) during string construction.
                If `False`, incomplete tuples will raise an error.
            form: Unicode normalization form applied to the final result.
                The value must be either `'NFC'`, `'NFKC'`, `'NFD'`, or `'NFKD'`.
                Pass `None` to skip normalization.

        Returns:
            The combined and normalized string.

        Raises:
            ValueError: If `ignore_ellipsis` is `False` and the tuple contains wildcards.
        """
        if not ignore_ellipsis and not self.is_complete:
            raise ValueError("cannot convert wildcards to string")

        if self.is_complete:
            raw_string = "".join(cast(tuple[str, ...], self._data))
        else:
            raw_string = "".join(c for c in self._data if type(c) is str)

        if form is None:
            return raw_string

        return unicodedata.normalize(form, raw_string)

    def union(self, other: Iterable[Pattern]) -> PatternTuple:
        """Combines two PatternTuple slot-by-slot, filling wildcards from either side.

        Args:
            other: The other pattern sequence to merge into this one.

        Returns:
            A new `PatternTuple` with the union of non-wildcard slots from both sequences.

        Raises:
            ValueError: If `other` is of a different length, or if both tuples contain
                conflicting (non-equal) non-wildcard characters at the same slot position.
        """
        if type(other) is not PatternTuple:
            other = PatternTuple(other)

        s_data = self._data
        o_data = other._data

        if (s_len := len(s_data)) != len(o_data):
            raise ValueError(f"expected length of {s_len}, got {len(o_data)}")

        if self is other or s_data == o_data:
            return self

        s_mask = self.mask
        o_mask = other.mask

        for idx in iterate_bits(s_mask & o_mask):
            if s_data[idx] != o_data[idx]:
                raise ValueError(
                    f"conflicting slot at index {idx}: "
                    + f"'{s_data[idx]}' and '{o_data[idx]}'"
                )

        if self.is_complete:
            return self

        if (s_mask & o_mask) == o_mask:
            return self

        if (s_mask & o_mask) == s_mask:
            # If 'other' was just an Iterable (e.g., list/tuple), wrap its data in PatternTuple
            instance = object.__new__(PatternTuple)
            instance._data = tuple(other)  # or other._data if converted earlier
            instance.mask = o_mask
            instance.weight = o_mask.bit_count()
            instance.full_mask = (1 << s_len) - 1
            return instance

        new_items: list[Pattern] = list(s_data)

        for idx in iterate_bits((~s_mask) & o_mask):
            new_items[idx] = o_data[idx]

        new_mask = s_mask | o_mask
        instance = object.__new__(PatternTuple)
        instance._data = tuple(new_items)
        instance.mask = new_mask
        instance.weight = new_mask.bit_count()
        instance.full_mask = (1 << s_len) - 1
        return instance

    def separate(self) -> set[PatternTuple]:
        """Decomposes this pattern tuple into individual single-slot PatternTuple.

        Returns:
            A set of `PatternTuple` instances, each having exactly one populated slot
            from `self` and wildcards in all other positions.
        """
        length = len(self._data)
        separated: set[PatternTuple] = set()
        s_data = self._data
        s_mask = self.mask

        for idx, lowest_bit in iterate_bits_with_values(s_mask):
            items: list[Pattern] = list(_get_wildcard_tuple(length))
            items[idx] = s_data[idx]

            instance = object.__new__(PatternTuple)
            instance._data = tuple(items)
            instance.mask = lowest_bit
            instance.weight = 1
            instance.full_mask = (1 << length) - 1
            separated.add(instance)

        return separated

    def separate_by_partitions(
        self,
        partitions: Sequence[AbstractSet[int]],
    ) -> set[PatternTuple]:
        """Decomposes this pattern tuple into individual PatternTuple instances by index partitions.

        Args:
            partitions: A sequence of sets containing slot indices, defining the
                groups of positions to extract.

        Returns:
            A set of `PatternTuple` instances, each having slots from `self` populated
            according to a partition mask, with wildcards in all other positions.

        Raises:
            ValueError: If the length of `partitions` does not match the length of `self`.
        """
        if len(partitions) != len(self):
            raise ValueError(
                f"expected partitions length of {len(self)}, got {len(partitions)}"
            )

        filter_self = self.filter
        separated: set[PatternTuple] = set()

        for partition in partitions:
            mask = 0

            for idx in partition:
                mask |= 1 << idx

            if mask and (filtered := filter_self(mask)).mask != 0:
                separated.add(filtered)

        return separated

    def satisfies(self, other: Iterable[Pattern]) -> bool:
        """Determines if this pattern tuple is compatible with another without conflict.

        Two PatternTuple satisfy each other if all overlapping non-wildcard slots match.

        Args:
            other: The sequence to check against.

        Returns:
            `True` if there are no conflicting slot values, `False` otherwise.

        Raises:
            ValueError: If `other` is of a different length.
        """
        if type(other) is not PatternTuple:
            other = PatternTuple(other)

        s_data = self._data
        o_data = other._data

        if len(s_data) != len(o_data):
            raise ValueError(f"expected length of {len(s_data)}, got {len(o_data)}")

        s_mask = self.mask
        o_mask = other.mask
        overlap = s_mask & o_mask

        if not overlap:
            return True

        if s_data == o_data:
            return True

        for idx in iterate_bits(overlap):
            if s_data[idx] != o_data[idx]:
                return False

        return True

    def intersection(self, other: Iterable[Pattern]) -> PatternTuple:
        """Calculates the slot-wise intersection of two PatternTuple.

        Only slots that are populated with identical values in both patterns
        are retained in the output; all other slots become wildcards (`...`).

        Args:
            other: The sequence to intersect with.

        Returns:
            A new `PatternTuple` containing matching common values and wildcards elsewhere.

        Raises:
            ValueError: If `other` is of a different length.
        """
        if type(other) is not PatternTuple:
            other = PatternTuple(other)

        s_data = self._data
        o_data = other._data

        if (data_len := len(s_data)) != len(o_data):
            raise ValueError(f"expected length of {data_len}, got {len(o_data)}")

        s_mask = self.mask
        o_mask = other.mask
        overlap = s_mask & o_mask

        if not overlap:
            instance = object.__new__(PatternTuple)
            instance._data = _get_wildcard_tuple(data_len)
            instance.mask = 0
            instance.weight = 0
            instance.full_mask = (1 << data_len) - 1
            return instance

        if s_data == o_data:
            return self

        new_items: list[Pattern] = list(_get_wildcard_tuple(data_len))
        new_mask = 0

        for idx, lowest_bit in iterate_bits_with_values(overlap):
            if (s_p := s_data[idx]) == o_data[idx]:
                new_items[idx] = s_p
                new_mask |= lowest_bit

        instance = object.__new__(PatternTuple)
        instance._data = tuple(new_items)
        instance.mask = new_mask
        instance.weight = new_mask.bit_count()
        instance.full_mask = (1 << data_len) - 1
        return instance

    def difference(self, other: Iterable[Pattern]) -> PatternTuple:
        """Calculates the slot-wise difference (relative complement) between two PatternTuple sequences.

        Removes matching populated slots found in `other` from `self`, replacing those positions
        with wildcards (`...`).

        Args:
            other: The sequence whose populated slots should be removed from `self`.

        Returns:
            A new `PatternTuple` with matching populated slots replaced by wildcards (`...`).

        Raises:
            ValueError: If `other` is of a different length, or if `other` contains a non-wildcard
                value that conflicts with a non-wildcard value in `self` at the same slot.
        """
        if type(other) is not PatternTuple:
            other = PatternTuple(other)

        s_data = self._data
        o_data = other._data

        if (s_len := len(s_data)) != len(o_data):
            raise ValueError(f"expected length of {s_len}, got {len(o_data)}")

        s_mask = self.mask
        o_mask = other.mask
        overlap = s_mask & o_mask

        if not overlap:
            return self

        for idx in iterate_bits(overlap):
            if s_data[idx] != o_data[idx]:
                raise ValueError(
                    f"conflicting slot at index {idx}: "
                    + f"'{s_data[idx]}' and '{o_data[idx]}'"
                )

        new_mask = s_mask & ~o_mask

        if new_mask == s_mask:
            return self

        new_items: list[Pattern] = list(_get_wildcard_tuple(s_len))

        for idx in iterate_bits(new_mask):
            new_items[idx] = s_data[idx]

        instance = object.__new__(PatternTuple)
        instance._data = tuple(new_items)
        instance.mask = new_mask
        instance.weight = new_mask.bit_count()
        instance.full_mask = self.full_mask
        return instance

    def filter(self, mask: int) -> PatternTuple:
        """Applies a bitmask filter, retaining elements only where bitmask bits are enabled.

        Unset bits in the filter mask cause the corresponding slots to be converted to wildcards.

        Args:
            mask: A bitmask integer specifying which slot indices to keep.

        Returns:
            A new `PatternTuple` retaining elements matching the mask.
        """
        s_mask = self.mask
        target_mask = mask & s_mask

        if target_mask == s_mask:
            return self

        data = self._data
        data_len = len(data)
        result: list[Pattern] = list(_get_wildcard_tuple(data_len))

        for idx in iterate_bits(target_mask):
            result[idx] = data[idx]

        instance = object.__new__(PatternTuple)
        instance._data = tuple(result)
        instance.mask = target_mask
        instance.weight = target_mask.bit_count()
        instance.full_mask = self.full_mask
        return instance

    @property
    def is_complete(self) -> bool:
        """Checks whether all slots in the tuple are populated with non-wildcard items.

        Returns:
            `True` if `mask` equals `full_mask`, `False` if any slot contains `...`.
        """
        return self.mask == self.full_mask

    @property
    def debug_str(self) -> str:
        """Formats the tuple elements into an easily readable tuple string for debug outputs.

        Returns:
            A string formatted like `('a', ..., 'b')`.
        """
        patterns = (
            "..." if pattern is ... else repr(pattern) for pattern in self._data
        )
        return f"({', '.join(patterns)})"

    @property
    def tsv(self) -> str:
        """Converts the sequence elements into a tab-separated string representation.

        Wildcard slots (`...`) are converted to empty strings.

        Returns:
            A tab-separated string where each component corresponds to a tuple slot.
        """
        return "\t".join(
            "..."
            if isinstance(pattern, EllipsisType)
            else ('""' if not pattern else pattern)
            for pattern in self._data
        )

    @classmethod
    def wildcards(cls, length: int) -> PatternTuple:
        """Creates a `PatternTuple` instance filled entirely with wildcard (`...`) elements.

        Args:
            length: The length (number of slots) of the wildcard PatternTuple.

        Returns:
            A new `PatternTuple` containing only Ellipsis (`...`) wildcards.
        """
        instance = object.__new__(cls)
        instance._data = _get_wildcard_tuple(length)
        instance.mask = 0
        instance.weight = 0
        instance.full_mask = (1 << length) - 1 if length > 0 else 0
        return instance


if TYPE_CHECKING:

    class CompletePatternTuple(PatternTuple):
        """Static typing refinement of PatternTuple with no wildcards.

        Represents a PatternTuple whose elements are all concrete strings.
        This class exists solely for static type checking and does not
        define a distinct runtime representation.
        """

        @overload
        def __getitem__(self, index: int) -> str: ...

        @overload
        def __getitem__(self, index: slice) -> CompletePatternTuple: ...

        @override
        def __getitem__(self, index: int | slice) -> str | CompletePatternTuple: ...

        @override
        def __iter__(self) -> Iterator[str]: ...


def is_complete_pattern_tuple(
    pattern_tuple: PatternTuple,
) -> TypeGuard[CompletePatternTuple]:
    """Check whether a PatternTuple contains no wildcards.

    Args:
        pattern_tuple: The pattern tuple to check.

    Returns:
        True if the pattern tuple is complete, meaning every element is
        concrete; otherwise, False.

    Note:
        This function narrows the static type to CompletePatternTuple
        when the check succeeds. It does not create a new instance or
        modify the underlying tuple.
    """
    return pattern_tuple.is_complete
