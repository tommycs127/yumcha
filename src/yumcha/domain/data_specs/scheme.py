"""Data specification containers for scheme definitions."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from itertools import chain
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet
    from typing import Literal

    from ..primitives.pattern import Pattern
    from ..primitives.relation import RawRelation


@dataclass(frozen=True)
class SchemeData:
    """Container holding parsed scheme specification data.

    Attributes:
        id: Unique identifier of the scheme system.
        intermediate_fields: Field (slot) names for the intermediate representation.
        intermediate_index_partitions: Index partition sets for each intermediate slot.
        intermediate_domains: Sets of allowed symbols for each intermediate slot.
        fields: Field (slot) names for the scheme.
        index_partitions: Index partition sets for each scheme slot.
        domains: Sets of allowed symbols for each scheme slot.
        bidirectional_relations: Bidirectional relations between intermediate and scheme tuples.
        forward_relations: Forward-only relations from intermediate to scheme tuples.
        reverse_relations: Reverse-only relations from scheme to intermediate tuples.
        negative_forward_sequences: Prohibited intermediate pattern sequences.
        negative_reverse_sequences: Prohibited scheme pattern sequences.
    """

    id: str

    intermediate_fields: Sequence[str]
    intermediate_index_partitions: Sequence[AbstractSet[int]]
    intermediate_domains: Sequence[AbstractSet[str]]

    fields: Sequence[str]
    index_partitions: Sequence[AbstractSet[int]]
    domains: Sequence[AbstractSet[str]]

    bidirectional_relations: Sequence[RawRelation]
    forward_relations: Sequence[RawRelation]
    reverse_relations: Sequence[RawRelation]

    negative_forward_sequences: Sequence[Sequence[Pattern]]
    negative_reverse_sequences: Sequence[Sequence[Pattern]]

    def __post_init__(self) -> None:
        """Validate slot counts across index partitions, domains, relations, and negations.

        Raises:
            ValueError: If any partition, domain, relation tuple, or negative
                sequence length does not match its corresponding slot count.
        """

        _validate_fields(
            side="intermediate",
            fields_length=self.intermediate_slot_length,
            index_partitions=self.intermediate_index_partitions,
            domains=self.intermediate_domains,
        )
        _validate_fields(
            side="scheme",
            fields_length=self.slot_length,
            index_partitions=self.index_partitions,
            domains=self.domains,
        )
        _validate_relations(
            intermediate_fields_length=self.intermediate_slot_length,
            scheme_fields_length=self.slot_length,
            bidirectional_relations=self.bidirectional_relations,
            forward_relations=self.forward_relations,
            reverse_relations=self.reverse_relations,
            negative_forward_sequences=self.negative_forward_sequences,
            negative_reverse_sequences=self.negative_reverse_sequences,
        )

    @cached_property
    def intermediate_slot_length(self) -> int:
        """The total number of slots in the intermediate scheme representation."""
        return len(self.intermediate_fields)

    @cached_property
    def slot_length(self) -> int:
        """The total number of slots in the target scheme representation."""
        return len(self.fields)


def _validate_fields(
    *,
    side: Literal["intermediate", "scheme"],
    fields_length: int,
    index_partitions: Sequence[AbstractSet[int]],
    domains: Sequence[AbstractSet[str]],
) -> None:
    """Ensure index partition and domain counts match `fields_length`."""
    if (index_partitions_length := len(index_partitions)) != fields_length:
        raise ValueError(
            f"expected the length of {side} index partitions "
            + f"to be {fields_length}, got {index_partitions_length}"
        )

    if (domains_length := len(domains)) != fields_length:
        raise ValueError(
            f"expected the length of {side} domains "
            + f"to be {fields_length}, got {domains_length}"
        )


def _validate_relations(
    *,
    intermediate_fields_length: int,
    scheme_fields_length: int,
    bidirectional_relations: Sequence[RawRelation],
    forward_relations: Sequence[RawRelation],
    reverse_relations: Sequence[RawRelation],
    negative_forward_sequences: Sequence[Sequence[Pattern]],
    negative_reverse_sequences: Sequence[Sequence[Pattern]],
) -> None:
    """Ensure relation tuples and negative sequences match their slot lengths."""

    def validate_tuple(
        side: Literal["intermediate", "scheme"],
        fields_length: int,
        pattern_sequence: Sequence[Pattern],
    ) -> None:
        if (tuple_length := len(pattern_sequence)) != fields_length:
            raise ValueError(
                f"expected the length of {side} pattern sequence "
                + f"to be {fields_length}, got {tuple_length}"
            )

    for _, intermediate_tuple, scheme_tuple in chain(
        bidirectional_relations,
        forward_relations,
        reverse_relations,
    ):
        validate_tuple("intermediate", intermediate_fields_length, intermediate_tuple)
        validate_tuple("scheme", scheme_fields_length, scheme_tuple)

    for intermediate_tuple in negative_forward_sequences:
        validate_tuple("intermediate", intermediate_fields_length, intermediate_tuple)

    for scheme_tuple in negative_reverse_sequences:
        validate_tuple("scheme", scheme_fields_length, scheme_tuple)
