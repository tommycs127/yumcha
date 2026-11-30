"""Parser for scheme body rows into domains, relations, and negative sequences."""

from __future__ import annotations

from types import EllipsisType
from typing import TYPE_CHECKING

from .....domain.primitives.directives.scheme import (
    FROM_INTERMEDIATE,
    FROM_SCHEME,
    SchemeDirective,
    SchemeNegativeDirective,
)
from .....domain.primitives.pattern_tuple import PatternTuple

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .....domain.primitives.relation import RawRelation


def parse_data(
    data: Sequence[Sequence[str]],
    intermediate_index_partitions: Sequence[set[int]],
    scheme_index_partitions: Sequence[set[int]],
) -> tuple[
    list[set[str]],
    list[set[str]],
    list[RawRelation],
    list[RawRelation],
    list[RawRelation],
    list[PatternTuple],
    list[PatternTuple],
]:
    """Parse scheme data rows into slot domains, directional relations, and negatives.

    Args:
        data: Body rows following the header row, each containing a directive
            followed by intermediate and scheme slot values.
        intermediate_index_partitions: Partitioned scheme slot indexes per
            intermediate slot.
        scheme_index_partitions: Index partition sets for scheme slots.

    Returns:
        Tuple of `(intermediate_domains, scheme_domains, bidirectional_relations,
        forward_relations, reverse_relations, negative_forward_sequences,
        negative_reverse_sequences)`.

    Raises:
        ValueError: If a row uses an unknown directive, duplicates an
            intermediate or scheme tuple where disallowed, or fails partition
            validation.
    """
    intermediate_slot_length = len(intermediate_index_partitions)
    scheme_slot_length = len(scheme_index_partitions)

    intermediate_end = 1 + intermediate_slot_length
    scheme_end = intermediate_end + scheme_slot_length

    intermediate_domains: list[set[str]] = [
        set() for _ in range(intermediate_slot_length)
    ]
    scheme_domains: list[set[str]] = [set() for _ in range(scheme_slot_length)]

    bidirectional_relations: list[RawRelation] = []
    forward_relations: list[RawRelation] = []
    reverse_relations: list[RawRelation] = []

    append_bidirectional_relation = bidirectional_relations.append
    append_forward_relation = forward_relations.append
    append_reverse_relation = reverse_relations.append

    negative_forward_sequences: list[PatternTuple] = []
    negative_reverse_sequences: list[PatternTuple] = []

    append_negative_forward_sequence = negative_forward_sequences.append
    append_negative_reverse_sequence = negative_reverse_sequences.append

    seen_intermediate_tuples: set[PatternTuple] = set()
    seen_scheme_tuples: set[PatternTuple] = set()

    add_seen_intermediate_tuple = seen_intermediate_tuples.add
    add_seen_scheme_tuple = seen_scheme_tuples.add

    for line_no, item in enumerate(data, start=2):
        directive = item[0]
        intermediate_tuple = PatternTuple(item[1:intermediate_end])
        scheme_tuple = PatternTuple(item[intermediate_end:scheme_end])

        if not directive or not intermediate_tuple or not scheme_tuple:
            continue

        try:
            directive_enum = SchemeDirective(directive)
        except ValueError:
            try:
                directive_enum = SchemeNegativeDirective(directive)
            except ValueError as e:
                raise ValueError(
                    f"unknown directive {directive!r} at line {line_no}"
                ) from e

        if type(directive_enum) is SchemeDirective:
            if (
                directive_enum in FROM_INTERMEDIATE
                and intermediate_tuple in seen_intermediate_tuples
            ):
                raise ValueError(
                    f"duplicated intermediate tuple {intermediate_tuple.debug_str} "
                    + f"at line {line_no}"
                )

            if directive_enum in FROM_SCHEME and scheme_tuple in seen_scheme_tuples:
                raise ValueError(
                    f"duplicated scheme tuple {scheme_tuple.debug_str} "
                    + f"at line {line_no}"
                )

            try:
                _validate_partition(
                    intermediate_tuple,
                    scheme_tuple,
                    intermediate_index_partitions,
                )
            except (ValueError, TypeError, IndexError) as e:
                raise ValueError(
                    f"invalid partition constraint at line {line_no}: {e}"
                ) from e

            _update_domains(intermediate_domains, intermediate_tuple)
            _update_domains(scheme_domains, scheme_tuple)

            relation = (directive_enum, intermediate_tuple, scheme_tuple)

            match directive_enum:
                case SchemeDirective.FORWARD:
                    append_forward_relation(relation)
                case SchemeDirective.REVERSE:
                    append_reverse_relation(relation)
                case SchemeDirective.BIDIRECTIONAL:
                    append_bidirectional_relation(relation)

            if directive_enum in FROM_INTERMEDIATE:
                add_seen_intermediate_tuple(intermediate_tuple)
            if directive_enum in FROM_SCHEME:
                add_seen_scheme_tuple(scheme_tuple)

        elif type(directive_enum) is SchemeNegativeDirective:
            match directive_enum:
                case SchemeNegativeDirective.FORWARD:
                    append_negative_forward_sequence(intermediate_tuple)
                case SchemeNegativeDirective.REVERSE:
                    append_negative_reverse_sequence(scheme_tuple)
                case SchemeNegativeDirective.BIDIRECTIONAL:
                    try:
                        _validate_partition(
                            intermediate_tuple,
                            scheme_tuple,
                            intermediate_index_partitions,
                        )
                    except (ValueError, TypeError, IndexError) as e:
                        raise ValueError(
                            f"invalid negative constraints at line {line_no}: {e}"
                        ) from e

                    append_negative_forward_sequence(intermediate_tuple)
                    append_negative_reverse_sequence(scheme_tuple)

    return (
        intermediate_domains,
        scheme_domains,
        bidirectional_relations,
        forward_relations,
        reverse_relations,
        negative_forward_sequences,
        negative_reverse_sequences,
    )


def _validate_partition(
    intermediate_tuple: PatternTuple,
    scheme_tuple: PatternTuple,
    intermediate_index_partitions: Sequence[set[int]],
) -> None:
    """Validate that pattern types align across partitioned intermediate and scheme slots.

    Args:
        intermediate_tuple: Parsed intermediate pattern tuple.
        scheme_tuple: Parsed scheme pattern tuple.
        intermediate_index_partitions: Partitioned scheme slot indexes per
            intermediate slot.

    Raises:
        ValueError: If `intermediate_tuple` length does not match
            `intermediate_index_partitions`.
        IndexError: If a partition references a scheme slot outside `scheme_tuple`.
        TypeError: If a partitioned scheme slot pattern type does not match its
            corresponding intermediate slot pattern type.
    """
    if len(intermediate_tuple) != len(intermediate_index_partitions):
        raise ValueError(
            "unmatched length of intermediate tuple and its index partitions"
        )

    for pattern, partition in zip(intermediate_tuple, intermediate_index_partitions):
        intermediate_pattern_type = type(pattern)

        for scheme_slot in partition:
            try:
                scheme_pattern_type = type(scheme_tuple[scheme_slot])
            except IndexError as e:
                raise IndexError(
                    f"scheme slot index {scheme_slot} out of range for scheme tuple "
                    + f"of length {len(scheme_tuple)}"
                ) from e

            if scheme_pattern_type is not intermediate_pattern_type:
                raise TypeError(
                    f"unmatched type for slot {scheme_slot} in scheme tuple: "
                    + f"expected {intermediate_pattern_type.__name__}, "
                    + f"got {scheme_pattern_type.__name__}"
                )


def _update_domains(domains: list[set[str]], pattern_tuple: PatternTuple) -> None:
    """Add non-wildcard slot values from `pattern_tuple` into `domains`.

    Args:
        domains: Per-slot value sets updated in place.
        pattern_tuple: Pattern tuple whose concrete (`...` excluded) entries are
            added to `domains`.
    """
    for domain, pattern in zip(domains, pattern_tuple):
        if type(pattern) is not EllipsisType:
            domain.add(pattern)
