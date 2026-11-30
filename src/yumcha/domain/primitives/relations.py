"""Collection container models for scheme relations.

Provides a wrapper class for managing collections of relation mappings between
intermediate and scheme pattern tuples.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING

from ...utils.bit import iterate_bits
from .indexed_relation import IndexedRelation

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from .pattern_tuple import PatternTuple
    from .relation import Relation


@dataclass(frozen=True)
class Relations:
    """An immutable collection of `Relation` objects.

    Provides sequence-like access and convenient properties for inspecting
    intermediate and scheme pattern tuples across all stored relations.

    Attributes:
        data: Tuple containing the stored `Relation` instances.
    """

    data: tuple[Relation, ...]

    def __init__(self, data: Sequence[Relation]):
        object.__setattr__(self, "data", tuple(data))

    def __post_init__(self):
        if not self.data:
            raise ValueError('empty sequence of "Relation" instance')

    def __iter__(self) -> Iterator[Relation]:
        return iter(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __getitem__(self, index: int) -> Relation:
        return self.data[index]

    def __add__(self, other: Relations) -> Relations:
        return self.concatenate(other)

    @cached_property
    def intermediate_pattern_tuples(self) -> tuple[PatternTuple, ...]:
        """Tuple of intermediate pattern tuples across all relations."""
        return tuple(relation.intermediate_pattern_tuple for relation in self.data)

    @cached_property
    def intermediate_slot_length(self) -> int:
        """Length of the intermediate pattern tuples."""
        return len(next(iter(self.data)).intermediate_pattern_tuple)

    @cached_property
    def scheme_pattern_tuples(self) -> tuple[PatternTuple, ...]:
        """Tuple of scheme pattern tuples across all relations."""
        return tuple(relation.scheme_pattern_tuple for relation in self.data)

    @cached_property
    def scheme_slot_length(self) -> int:
        """Length of the scheme pattern tuples."""
        return len(next(iter(self.data)).scheme_pattern_tuple)

    def concatenate(self, other: Relations) -> Relations:
        """Concatenates another `Relations` collection to this one.

        Args:
            other: The `Relations` instance to append.

        Returns:
            A new `Relations` collection containing relations from both collections.
        """
        return Relations(self.data + other.data)

    def sort_by_weight(self, reverse: bool = True) -> Relations:
        """Return a new ``Relations`` collection containing the stored relations
        sorted by the weight of their intermediate pattern tuples.

        Args:
            reverse: If `True` (default), sorts in descending order.

        Returns:
            A new `Relations` instance with the relations ordered accordingly.
        """

        def get_sort_key(relation: Relation) -> tuple[int, int]:
            intermediate_pattern_tuple = relation.intermediate_pattern_tuple
            return intermediate_pattern_tuple.weight, -intermediate_pattern_tuple.mask

        sorted_data = sorted(self.data, key=get_sort_key, reverse=reverse)
        return Relations(sorted_data)

    @cached_property
    def element_mask(self) -> int:
        return sum(
            1 << idx
            for idx, relation in enumerate(self.data)
            if relation.intermediate_pattern_tuple.weight == 1
        )

    def extract_by_mask(self, mask: int) -> Iterable[IndexedRelation]:
        for idx in iterate_bits(mask):
            yield IndexedRelation(idx, self.data[idx])
