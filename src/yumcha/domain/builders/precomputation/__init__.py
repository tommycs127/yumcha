"""Precompute implicit negative pattern sequences from relation collisions.

Identifies candidate target pattern combinations that collide across relations
while still satisfying a relation's source pattern constraints, producing
`NegativePatternTuple` suggestions for pruning or user feedback.
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from ....exceptions import EmptyPartitionError
from ....utils.bit import iterate_bits
from ...primitives.directives import SchemeDirective
from ...primitives.negative_pattern_tuple import NegativePatternTuple
from ...primitives.relation_partition import RelationPartition

if TYPE_CHECKING:
    from ....core.relation_indexer import RelationIndexer
    from ...primitives.pattern import Pattern
    from ...primitives.pattern_tuple import PatternTuple
    from ...primitives.relation import Relation
    from ...primitives.relations import Relations
    from .protocols import (
        ExtractByMaskFn,
        GetPatternTupleFn,
        GetReducedPatternTupleFn,
        QueryMaskFn,
    )


def _get_collision_map(
    *,
    relations: Relations,
    skip_directive: SchemeDirective,
    get_source_pattern_tuple_fn: GetPatternTupleFn,
    get_target_pattern_tuple_fn: GetPatternTupleFn,
    query_source_mask_fn: QueryMaskFn,
) -> dict[Relation, dict[int, list[PatternTuple]]]:
    """Find target pattern collisions among relations sharing source candidates.

    Args:
        relations: Ordered collection of relations to inspect.
        skip_directive: Relation directive to exclude from analysis.
        get_source_pattern_tuple_fn: Extracts the source `PatternTuple` from a
            relation.
        get_target_pattern_tuple_fn: Extracts the target `PatternTuple` from a
            relation.
        query_source_mask_fn: Returns a bitmask of candidate relations matching a
            source `PatternTuple`.

    Returns:
        Mapping from each non-skipped relation (with source weight greater than
        or equal to 2) to a mapping of target bitmask to colliding target
        `PatternTuple`s that differ on at least one overlapping slot.
    """
    collision_map: dict[Relation, dict[int, list[PatternTuple]]] = {}

    sub_mask = (1 << len(relations)) - 1

    for idx, relation in enumerate(relations):
        sub_mask ^= 1 << idx

        if relation.directive is skip_directive:
            continue

        source_pattern_tuple = get_source_pattern_tuple_fn(relation)

        if source_pattern_tuple.weight < 2:
            continue

        target_pattern_tuple = get_target_pattern_tuple_fn(relation)
        target_pattern_tuple_mask = target_pattern_tuple.mask

        components: dict[int, list[PatternTuple]] = defaultdict(list)
        mask = query_source_mask_fn(source_pattern_tuple)

        for sub_idx in iterate_bits(mask & sub_mask):
            sub_relation = relations[sub_idx]

            sub_target_pattern_tuple = get_target_pattern_tuple_fn(sub_relation)
            sub_target_pattern_tuple_mask = sub_target_pattern_tuple.mask

            if sub_target_pattern_tuple_mask & ~target_pattern_tuple_mask:
                continue

            collided_target_mask = (
                target_pattern_tuple_mask & sub_target_pattern_tuple_mask
            )

            if not collided_target_mask:
                continue

            if all(
                target_pattern_tuple[slot] == sub_target_pattern_tuple[slot]
                for slot in iterate_bits(collided_target_mask)
            ):
                continue

            components[sub_target_pattern_tuple_mask].append(sub_target_pattern_tuple)

        if len(components) < 1:
            continue

        collision_map[relation] = components

    return collision_map


def _find_implicit_negative_sequences(
    *,
    collision_map: dict[Relation, dict[int, list[PatternTuple]]],
    get_source_pattern_tuple_fn: GetPatternTupleFn,
    get_target_pattern_tuple_fn: GetPatternTupleFn,
    pattern_map: list[dict[Pattern, set[PatternTuple]]],
    query_target_mask_fn: QueryMaskFn,
    extract_by_mask: ExtractByMaskFn,
    get_reduced_source_pattern_tuple_fn: GetReducedPatternTupleFn,
) -> tuple[NegativePatternTuple, ...]:
    """Turn target collisions into deduplicated implicit negative sequences.

    Args:
        collision_map: Colliding target pattern tuples grouped by relation and
            target bitmask.
        get_source_pattern_tuple_fn: Extracts the source `PatternTuple` from a
            relation.
        get_target_pattern_tuple_fn: Extracts the target `PatternTuple` from a
            relation.
        pattern_map: Per-slot mapping from pattern to candidate target
            `PatternTuple`s, used to skip slots with ambiguous fan-out.
        query_target_mask_fn: Computes a target index bitmask for a combined
            candidate tuple.
        extract_by_mask: Extracts raw partition data for a target bitmask.
        get_reduced_source_pattern_tuple_fn: Extracts the reduced source
            `PatternTuple` from a constructed `RelationPartition`.

    Returns:
        Deduplicated tuple of `NegativePatternTuple` instances (preserving
        first-seen order) whose partitions still satisfy the relation's source
        pattern tuple.
    """
    implicit_invalid_pattern_tuples: list[NegativePatternTuple] = []
    append_implicit_invalid_pattern_tuple = implicit_invalid_pattern_tuples.append

    for relation, sub_collision_map in collision_map.items():
        satisfies = get_source_pattern_tuple_fn(relation).satisfies

        target_pattern_tuple = get_target_pattern_tuple_fn(relation)
        target_pattern_tuple_filter = target_pattern_tuple.filter

        for mask, collided_pattern_tuples in sub_collision_map.items():
            innocent_slots = target_pattern_tuple_filter(~mask)

            # Skip negation if any innocent source pattern maps to multiple target patterns,
            # otherwise it will prematurely prune the search branch.
            if any(
                pattern is not ...
                and pattern != ""
                and len(pattern_map[slot][pattern]) > 1
                for slot, pattern in enumerate(innocent_slots)
            ):
                continue

            union = innocent_slots.union

            for collided_pattern_tuple in collided_pattern_tuples:
                candidate = union(collided_pattern_tuple)
                implicit_invalid_pattern_tuple_mask = query_target_mask_fn(
                    candidate,
                    ignore_ellipsis=True,
                )

                try:
                    partition = RelationPartition(
                        extract_by_mask(implicit_invalid_pattern_tuple_mask)
                    )
                except EmptyPartitionError:
                    continue

                if satisfies(get_reduced_source_pattern_tuple_fn(partition)):
                    negative_pattern_tuple = NegativePatternTuple(
                        candidate,
                        suggestion=target_pattern_tuple,
                    )
                    append_implicit_invalid_pattern_tuple(negative_pattern_tuple)

    return tuple(dict.fromkeys(implicit_invalid_pattern_tuples))


def _get_implicit_negative_sequences(
    *,
    relations: Relations,
    skip_directive: SchemeDirective,
    get_source_pattern_tuple_fn: GetPatternTupleFn,
    get_target_pattern_tuple_fn: GetPatternTupleFn,
    pattern_map: list[dict[Pattern, set[PatternTuple]]],
    query_source_mask_fn: QueryMaskFn,
    query_target_mask_fn: QueryMaskFn,
    get_reduced_source_pattern_tuple_fn: GetReducedPatternTupleFn,
) -> tuple[NegativePatternTuple, ...]:
    """Compute implicit negative sequences for a directional source/target pair.

    Args:
        relations: Ordered collection of relations to analyze.
        skip_directive: Relation directive to skip when scanning relations.
        get_source_pattern_tuple_fn: Extracts the source `PatternTuple` from a
            relation.
        get_target_pattern_tuple_fn: Extracts the target `PatternTuple` from a
            relation.
        pattern_map: Per-slot pattern-to-tuple lookup used to guard against
            over-pruning ambiguous slots.
        query_source_mask_fn: Queries candidate relation bitmasks from a source
            `PatternTuple`.
        query_target_mask_fn: Queries target index bitmasks from a candidate
            target `PatternTuple`.
        get_reduced_source_pattern_tuple_fn: Extracts the reduced source
            `PatternTuple` from a `RelationPartition`.

    Returns:
        Deduplicated tuple of `NegativePatternTuple` suggestions for the
        configured direction.
    """
    collision_map = _get_collision_map(
        relations=relations,
        skip_directive=skip_directive,
        get_source_pattern_tuple_fn=get_source_pattern_tuple_fn,
        get_target_pattern_tuple_fn=get_target_pattern_tuple_fn,
        query_source_mask_fn=query_source_mask_fn,
    )

    return _find_implicit_negative_sequences(
        collision_map=collision_map,
        get_source_pattern_tuple_fn=get_source_pattern_tuple_fn,
        get_target_pattern_tuple_fn=get_target_pattern_tuple_fn,
        pattern_map=pattern_map,
        query_target_mask_fn=query_target_mask_fn,
        extract_by_mask=relations.extract_by_mask,
        get_reduced_source_pattern_tuple_fn=get_reduced_source_pattern_tuple_fn,
    )


def get_implicit_negative_forward_sequences(
    *,
    relations: Relations,
    relation_indexer: RelationIndexer,
) -> tuple[NegativePatternTuple, ...]:
    """Get implicit negative sequences in the forward direction.

    Treats `scheme_pattern_tuple` as the source and
    `intermediate_pattern_tuple` as the target, skipping relations with
    `SchemeDirective.FORWARD`.

    Args:
        relations: Ordered collection of relations to analyze.
        relation_indexer: Indexer providing intermediate pattern lookups and
            scheme/intermediate mask queries.

    Returns:
        Deduplicated tuple of forward `NegativePatternTuple` suggestions.
    """

    def get_source_pattern_tuple_fn(relation: Relation) -> PatternTuple:
        return relation.scheme_pattern_tuple

    def get_target_pattern_tuple_fn(relation: Relation) -> PatternTuple:
        return relation.intermediate_pattern_tuple

    def get_reduced_source_pattern_tuple_fn(
        partition: RelationPartition,
    ) -> PatternTuple:
        return partition.reduced_scheme_pattern_tuple

    return _get_implicit_negative_sequences(
        relations=relations,
        skip_directive=SchemeDirective.FORWARD,
        get_source_pattern_tuple_fn=get_source_pattern_tuple_fn,
        get_target_pattern_tuple_fn=get_target_pattern_tuple_fn,
        pattern_map=relation_indexer._intermediate_pattern_map,
        query_source_mask_fn=relation_indexer.query_scheme_mask,
        query_target_mask_fn=relation_indexer.query_intermediate_mask,
        get_reduced_source_pattern_tuple_fn=get_reduced_source_pattern_tuple_fn,
    )


def get_implicit_negative_reverse_sequences(
    *,
    relations: Relations,
    relation_indexer: RelationIndexer,
) -> tuple[NegativePatternTuple, ...]:
    """Get implicit negative sequences in the reverse direction.

    Treats `intermediate_pattern_tuple` as the source and
    `scheme_pattern_tuple` as the target, skipping relations with
    `SchemeDirective.REVERSE`.

    Args:
        relations: Ordered collection of relations to analyze.
        relation_indexer: Indexer providing scheme pattern lookups and
            intermediate/scheme mask queries.

    Returns:
        Deduplicated tuple of reverse `NegativePatternTuple` suggestions.
    """

    def get_source_pattern_tuple_fn(relation: Relation) -> PatternTuple:
        return relation.intermediate_pattern_tuple

    def get_target_pattern_tuple_fn(relation: Relation) -> PatternTuple:
        return relation.scheme_pattern_tuple

    def get_reduced_source_pattern_tuple_fn(
        partition: RelationPartition,
    ) -> PatternTuple:
        return partition.reduced_intermediate_pattern_tuple

    return _get_implicit_negative_sequences(
        relations=relations,
        skip_directive=SchemeDirective.REVERSE,
        get_source_pattern_tuple_fn=get_source_pattern_tuple_fn,
        get_target_pattern_tuple_fn=get_target_pattern_tuple_fn,
        pattern_map=relation_indexer._scheme_pattern_map,
        query_source_mask_fn=relation_indexer.query_intermediate_mask,
        query_target_mask_fn=relation_indexer.query_scheme_mask,
        get_reduced_source_pattern_tuple_fn=get_reduced_source_pattern_tuple_fn,
    )
