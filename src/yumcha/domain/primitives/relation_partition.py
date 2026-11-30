"""Partition and reduce collections of scheme relations.

Provides `RelationPartition` for combining compatible indexed relations,
tracking excluded relations, and deriving reduced intermediate and scheme
pattern tuples. Also defines a protocol for complete partitions and a type
guard for checking partition completeness.
"""

from __future__ import annotations

from functools import cached_property
from typing import TYPE_CHECKING, Protocol

from ...exceptions import (
    ContradictoryPartitionError,
    EmptyPartitionError,
    UnformablePartitionError,
)
from .directives import SchemeDirective
from .pattern_tuple import PatternTuple

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from typing import Literal, TypeGuard

    from .indexed_relation import IndexedRelation
    from .pattern_tuple import CompletePatternTuple


FORWARD = SchemeDirective.FORWARD
REVERSE = SchemeDirective.REVERSE
BIDIRECTIONAL = SchemeDirective.BIDIRECTIONAL


class RelationPartition:
    """Combines compatible indexed relations into reduced pattern tuples.

    Relations are processed in input order. Each relation is checked against
    the accumulated intermediate and scheme pattern tuples. Relations that
    conflict with the accumulated tuples or add no new information are
    excluded from the partition.

    The accepted relations determine the reduced pattern tuples and the
    partition's overarching directive. A partition may be incomplete if either
    reduced tuple contains unfilled slots.
    """

    def __init__(self, relations: Iterable[IndexedRelation]):
        """Constructs a partition from an iterable of indexed relations.

        Relations are processed in input order and accepted when their pattern
        tuples can be combined with the accumulated tuples without conflict or
        redundancy. Excluded relations are retained separately as incompatible
        data.

        The directives of accepted relations determine the overarching directive
        and whether the partition is marked as roundtrippable.

        Args:
            relations: Indexed relations to combine into the partition.

        Raises:
            EmptyPartitionError: If `relations` contains no elements.
            IncompletePartitionError: If no intermediate or scheme pattern tuple
                can be formed.
            ContradictoryPartitionError: If accepted relations include both
                forward and reverse directives.
        """
        if not (_relations := list(relations)):
            raise EmptyPartitionError('empty sequence of "IndexedRelation" instance')

        reduced_intermediate_pattern_tuple: PatternTuple | None = None
        reduced_scheme_pattern_tuple: PatternTuple | None = None
        union = PatternTuple.union

        valid_indexes: list[int] = []
        invalid_indexes: list[int] = []
        append_valid_index = valid_indexes.append
        append_invalid_index = invalid_indexes.append

        directives: set[SchemeDirective] = set()
        add_directive = directives.add

        for idx, indexed_relation in enumerate(_relations):
            relation = indexed_relation.relation
            intermediate_pattern_tuple = relation.intermediate_pattern_tuple
            scheme_pattern_tuple = relation.scheme_pattern_tuple

            if (
                reduced_intermediate_pattern_tuple is None
                or reduced_scheme_pattern_tuple is None
            ):
                reduced_intermediate_pattern_tuple = intermediate_pattern_tuple
                reduced_scheme_pattern_tuple = scheme_pattern_tuple
                append_valid_index(idx)
                add_directive(relation.directive)
                continue

            try:
                new_intermediate_pattern_tuple = union(
                    reduced_intermediate_pattern_tuple,
                    intermediate_pattern_tuple,
                )
                new_scheme_pattern_tuple = union(
                    reduced_scheme_pattern_tuple,
                    scheme_pattern_tuple,
                )
            except ValueError:
                append_invalid_index(idx)
            else:
                if (
                    reduced_intermediate_pattern_tuple == new_intermediate_pattern_tuple
                    or reduced_scheme_pattern_tuple == new_scheme_pattern_tuple
                ):
                    append_invalid_index(idx)
                    continue

                reduced_intermediate_pattern_tuple = new_intermediate_pattern_tuple
                reduced_scheme_pattern_tuple = new_scheme_pattern_tuple
                append_valid_index(idx)
                add_directive(relation.directive)

        if reduced_intermediate_pattern_tuple is None:
            raise UnformablePartitionError(
                "data cannot form an intermediate pattern tuple",
            )

        if reduced_scheme_pattern_tuple is None:
            raise UnformablePartitionError(
                "data cannot form a scheme pattern tuple",
            )

        if FORWARD in directives and REVERSE in directives:
            raise ContradictoryPartitionError(
                "incompatible directives: "
                + f"FORWARD ({FORWARD.value!r}) and REVERSE ({REVERSE.value!r}) "
                + "cannot coexist in the same partition"
            )
        elif FORWARD in directives:
            _overarching_directive = FORWARD
        elif REVERSE in directives:
            _overarching_directive = REVERSE
        else:
            _overarching_directive = BIDIRECTIONAL

        _is_roundtrippable = BIDIRECTIONAL in directives

        self._data: tuple[IndexedRelation, ...] = tuple(
            _relations[idx] for idx in valid_indexes
        )
        self._incompatible_data: tuple[IndexedRelation, ...] = tuple(
            _relations[idx] for idx in invalid_indexes
        )
        self._overarching_directive: SchemeDirective = _overarching_directive
        self._is_roundtrippable: bool = _is_roundtrippable

        self._reduced_intermediate_pattern_tuple: PatternTuple = (
            reduced_intermediate_pattern_tuple
        )
        self._reduced_scheme_pattern_tuple: PatternTuple = reduced_scheme_pattern_tuple

    def __iter__(self) -> Iterator[IndexedRelation]:
        """Iterates over the accepted relations in input order."""
        return iter(self._data)

    def __len__(self) -> int:
        """Returns the number of accepted relations."""
        return len(self._data)

    def __getitem__(self, index: int) -> IndexedRelation:
        """Returns an accepted relation at the specified index.

        Args:
            index: Zero-based index into the accepted relations.

        Returns:
            The indexed relation at `index`.

        Raises:
            IndexError: If `index` is out of range.
        """
        return self._data[index]

    @property
    def data(self) -> tuple[IndexedRelation, ...]:
        """Gets the accepted relations in input order."""
        return self._data

    @property
    def incompatible_data(self) -> tuple[IndexedRelation, ...]:
        """Gets the relations excluded during partition construction.

        These relations either conflict with the accumulated pattern tuples or
        fail to add new information at the point where they are processed.
        """
        return self._incompatible_data

    @property
    def overarching_directive(self) -> SchemeDirective:
        """Gets the directive derived from the accepted relations.

        Returns `FORWARD` if any accepted relation is forward-directed,
        `REVERSE` if any is reverse-directed, and `BIDIRECTIONAL` otherwise.
        A partition containing both forward and reverse directives cannot be
        constructed successfully.
        """
        return self._overarching_directive

    @property
    def is_roundtrippable(self) -> bool:
        """Indicates whether any accepted relation is bidirectional.

        This property is true exactly when `BIDIRECTIONAL` occurs among the
        directives of the accepted relations. It does not independently verify
        that a conversion roundtrip succeeds.
        """
        return self._is_roundtrippable

    @cached_property
    def intermediate_pattern_tuples(self) -> list[PatternTuple]:
        """Gets the intermediate pattern tuples of accepted relations.

        The tuples are returned in the same order as their corresponding
        accepted relations.
        """
        return [
            indexed_relation.relation.intermediate_pattern_tuple
            for indexed_relation in self._data
        ]

    @cached_property
    def scheme_pattern_tuples(self) -> list[PatternTuple]:
        """Gets the scheme pattern tuples of accepted relations.

        The tuples are returned in the same order as their corresponding
        accepted relations.
        """
        return [
            indexed_relation.relation.scheme_pattern_tuple
            for indexed_relation in self._data
        ]

    @property
    def reduced_intermediate_pattern_tuple(self) -> PatternTuple:
        """Gets the combined intermediate pattern tuple.

        The tuple represents the constraints accumulated from accepted relations
        and may contain unfilled slots if the partition is incomplete.
        """
        return self._reduced_intermediate_pattern_tuple

    @property
    def reduced_scheme_pattern_tuple(self) -> PatternTuple:
        """Gets the combined scheme pattern tuple.

        The tuple represents the constraints accumulated from accepted relations
        and may contain unfilled slots if the partition is incomplete.
        """
        return self._reduced_scheme_pattern_tuple

    @cached_property
    def is_complete(self) -> bool:
        """Indicates whether both reduced pattern tuples are complete."""
        return (
            self.reduced_intermediate_pattern_tuple.is_complete
            and self.reduced_scheme_pattern_tuple.is_complete
        )

    def forward_equal(self, other: RelationPartition) -> bool:
        """Checks whether every scheme tuple in this partition occurs in another.

        The comparison uses the scheme pattern tuples of accepted relations.
        It does not require every tuple in `other` to occur in this partition.

        Args:
            other: The partition against which to compare scheme pattern tuples.

        Returns:
            `True` if every scheme pattern tuple in this partition has a match
            in `other`; otherwise, `False`.
        """
        for self_indexed_relation in self._data:
            self_pattern_tuple = self_indexed_relation.relation.scheme_pattern_tuple

            if not any(
                self_pattern_tuple
                == other_indexed_relation.relation.scheme_pattern_tuple
                for other_indexed_relation in other._data
            ):
                return False

        return True

    def reverse_equal(self, other: RelationPartition) -> bool:
        """Checks whether every intermediate tuple in this partition occurs in another.

        The comparison uses the intermediate pattern tuples of accepted relations.
        It does not require every tuple in `other` to occur in this partition.

        Args:
            other: The partition against which to compare intermediate pattern tuples.

        Returns:
            `True` if every intermediate pattern tuple in this partition has a
            match in `other`; otherwise, `False`.
        """
        for self_indexed_relation in self._data:
            self_pattern_tuple = (
                self_indexed_relation.relation.intermediate_pattern_tuple
            )

            if not any(
                self_pattern_tuple
                == other_indexed_relation.relation.intermediate_pattern_tuple
                for other_indexed_relation in other._data
            ):
                return False

        return True


class CompleteRelationPartition(Protocol):
    """Describes a relation partition whose reduced tuples are complete.

    Implementations expose the accepted and excluded relations, the
    overarching directive, roundtrippability, and complete reduced
    intermediate and scheme pattern tuples.
    """

    def __iter__(self) -> Iterator[IndexedRelation]: ...
    def __len__(self) -> int: ...
    def __getitem__(self, index: int) -> IndexedRelation: ...

    @property
    def data(self) -> tuple[IndexedRelation, ...]: ...

    @property
    def incompatible_data(self) -> tuple[IndexedRelation, ...]: ...

    @property
    def overarching_directive(self) -> SchemeDirective: ...

    @property
    def is_roundtrippable(self) -> bool: ...

    @property
    def reduced_intermediate_pattern_tuple(self) -> CompletePatternTuple: ...

    @property
    def reduced_scheme_pattern_tuple(self) -> CompletePatternTuple: ...

    @property
    def is_complete(self) -> Literal[True]: ...

    def forward_equal(self, other: CompleteRelationPartition) -> bool: ...
    def reverse_equal(self, other: CompleteRelationPartition) -> bool: ...


def is_complete_partition(
    relation_partition: RelationPartition,
) -> TypeGuard[CompleteRelationPartition]:
    """Checks whether a partition's reduced pattern tuples are both complete.

    Args:
        relation_partition: The partition to check.

    Returns:
        `True` if both reduced pattern tuples are complete; otherwise, `False`.
        When true, narrows the type to `CompleteRelationPartition`.
    """
    return relation_partition.is_complete
