"""Bitmask-based indexing and querying for directional relations between spaces."""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

from ...domain.primitives.directives import SchemeDirective
from ...domain.primitives.directives.scheme import FROM_INTERMEDIATE, FROM_SCHEME

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ...domain.primitives.pattern import Pattern
    from ...domain.primitives.pattern_tuple import PatternTuple
    from ...domain.primitives.relations import Relations


class RelationIndexer:
    """Bitmask indexer for relations between intermediate and scheme spaces.

    Classifies relations by directive (`FORWARD`, `REVERSE`, `BIDIRECTIONAL`),
    builds per-slot ellipsis and pattern bitmasks along with partition-filtered
    pattern maps, and supports fast bitwise querying.
    """

    def __init__(
        self,
        relations: Relations,
        intermediate_index_partitions: Sequence[frozenset[int]],
        scheme_index_partitions: Sequence[frozenset[int]],
    ) -> None:
        """Initialize a `RelationIndexer` from relations and slot partitions.

        Args:
            relations: Collection of relations with directives and intermediate
                and scheme pattern tuples.
            intermediate_index_partitions: Slot index partitions for the
                intermediate pattern space.
            scheme_index_partitions: Slot index partitions for the scheme
                pattern space.
        """
        directive_masks_map: dict[SchemeDirective, int] = defaultdict(int)

        for idx, relation in enumerate(relations):
            bit = 1 << idx
            directive_masks_map[relation.directive] |= bit

        bidirectional_mask = directive_masks_map[SchemeDirective.BIDIRECTIONAL]
        forward_mask = directive_masks_map[SchemeDirective.FORWARD]
        reverse_mask = directive_masks_map[SchemeDirective.REVERSE]

        self._bidirectional_mask: int = bidirectional_mask
        self._forward_mask: int = forward_mask
        self._reverse_mask: int = reverse_mask

        self._intermediate_mask: int = bidirectional_mask | forward_mask
        self._scheme_mask: int = bidirectional_mask | reverse_mask
        self._full_mask: int = bidirectional_mask | forward_mask | reverse_mask

        def new_defaultdict_list[T](
            slot_length: int,
            type_: type[T],
        ) -> list[dict[Pattern, T]]:
            """Create a per-slot list of `defaultdict` instances of `type_`.

            Args:
                slot_length: Number of slots to allocate.
                type_: Factory callable or type passed to `defaultdict`.

            Returns:
                List of length `slot_length` containing fresh `defaultdict`s.
            """
            return [defaultdict(type_) for _ in range(slot_length)]

        intermediate_slot_length = len(intermediate_index_partitions)
        scheme_slot_length = len(scheme_index_partitions)

        self._intermediate_ellipsis_masks: list[int] = [0] * intermediate_slot_length
        self._scheme_ellipsis_masks: list[int] = [0] * scheme_slot_length

        self._intermediate_str_mask_maps: list[dict[Pattern, int]] = (
            new_defaultdict_list(intermediate_slot_length, int)
        )
        self._scheme_str_mask_maps: list[dict[Pattern, int]] = new_defaultdict_list(
            scheme_slot_length, int
        )

        self._intermediate_pattern_map: list[dict[Pattern, set[PatternTuple]]] = (
            new_defaultdict_list(intermediate_slot_length, set)
        )
        self._scheme_pattern_map: list[dict[Pattern, set[PatternTuple]]] = (
            new_defaultdict_list(scheme_slot_length, set)
        )

        self._build_index(
            intermediate_index_partitions=intermediate_index_partitions,
            scheme_index_partitions=scheme_index_partitions,
            relations=relations,
        )

    def _build_index(
        self,
        *,
        intermediate_index_partitions: Sequence[frozenset[int]],
        scheme_index_partitions: Sequence[frozenset[int]],
        relations: Relations,
    ) -> None:
        """Populate per-slot bitmasks and pattern maps from `relations`.

        Args:
            intermediate_index_partitions: Slot index partitions for the
                intermediate pattern space.
            scheme_index_partitions: Slot index partitions for the scheme
                pattern space.
            relations: Relations to index by bit position.
        """
        intermediate_ellipsis_masks = self._intermediate_ellipsis_masks
        scheme_ellipsis_masks = self._scheme_ellipsis_masks

        intermediate_str_mask_maps = self._intermediate_str_mask_maps
        scheme_str_mask_maps = self._scheme_str_mask_maps

        intermediate_pattern_map = self._intermediate_pattern_map
        scheme_pattern_map = self._scheme_pattern_map

        intermediate_slot_length = len(intermediate_index_partitions)
        scheme_slot_length = len(scheme_index_partitions)

        build_pattern_masks = self._build_pattern_masks
        build_pattern_map = self._build_pattern_map

        for idx, relation in enumerate(relations):
            bit = 1 << idx

            directive = relation.directive
            intermediate_pattern_tuple = relation.intermediate_pattern_tuple
            scheme_pattern_tuple = relation.scheme_pattern_tuple

            if directive in FROM_INTERMEDIATE:
                build_pattern_masks(
                    pattern_tuple=intermediate_pattern_tuple,
                    expected_slot_length=intermediate_slot_length,
                    ellipsis_masks=intermediate_ellipsis_masks,
                    str_mask_maps=intermediate_str_mask_maps,
                    bit=bit,
                )

                build_pattern_map(
                    key_pattern_tuple=scheme_pattern_tuple,
                    value_pattern_tuple=intermediate_pattern_tuple,
                    index_partitions=scheme_index_partitions,
                    pattern_map=scheme_pattern_map,
                )

            if directive in FROM_SCHEME:
                build_pattern_masks(
                    pattern_tuple=scheme_pattern_tuple,
                    expected_slot_length=scheme_slot_length,
                    ellipsis_masks=scheme_ellipsis_masks,
                    str_mask_maps=scheme_str_mask_maps,
                    bit=bit,
                )

                build_pattern_map(
                    key_pattern_tuple=intermediate_pattern_tuple,
                    value_pattern_tuple=scheme_pattern_tuple,
                    index_partitions=intermediate_index_partitions,
                    pattern_map=intermediate_pattern_map,
                )

    @staticmethod
    def _build_pattern_masks(
        *,
        pattern_tuple: PatternTuple,
        expected_slot_length: int,
        ellipsis_masks: list[int],
        str_mask_maps: list[dict[Pattern, int]],
        bit: int,
    ) -> None:
        """Update ellipsis and pattern bitmasks for a single relation tuple.

        Args:
            pattern_tuple: Pattern tuple from the relation.
            expected_slot_length: Expected number of slots in `pattern_tuple`.
            ellipsis_masks: Per-slot bitmasks tracking `...` wildcard patterns.
            str_mask_maps: Per-slot maps from non-wildcard pattern to relation
                bitmask.
            bit: Bit `1 << idx` representing the relation being indexed.

        Raises:
            ValueError: If `len(pattern_tuple)` does not equal
                `expected_slot_length`.
        """
        if (pattern_tuple_length := len(pattern_tuple)) != expected_slot_length:
            raise ValueError(
                f"expected pattern tuple length of {expected_slot_length}, "
                + f"got {pattern_tuple_length}"
            )

        for slot, pattern in enumerate(pattern_tuple):
            if pattern is ...:
                ellipsis_masks[slot] |= bit
            else:
                str_mask_maps[slot][pattern] |= bit

    @staticmethod
    def _build_pattern_map(
        *,
        key_pattern_tuple: PatternTuple,
        value_pattern_tuple: PatternTuple,
        index_partitions: Sequence[frozenset[int]],
        pattern_map: list[dict[Pattern, set[PatternTuple]]],
    ) -> None:
        """Record partition-filtered value tuples under each key slot pattern.

        Args:
            key_pattern_tuple: Tuple supplying lookup keys per slot.
            value_pattern_tuple: Tuple filtered by each slot's partition mask.
            index_partitions: Partition index sets per slot in
                `key_pattern_tuple`.
            pattern_map: Per-slot mapping from pattern keys to sets of
                filtered `PatternTuple` values.
        """
        for slot, pattern in enumerate(key_pattern_tuple):
            mask_to_filter = sum(1 << idx for idx in index_partitions[slot])
            pattern_map[slot][pattern].add(value_pattern_tuple.filter(mask_to_filter))

    def query_intermediate_mask(
        self,
        pattern_tuple: Sequence[Pattern],
        *,
        ignore_ellipsis: bool = False,
    ) -> int:
        """Query relations matching an intermediate pattern sequence.

        Args:
            pattern_tuple: Sequence of intermediate patterns to match.
            ignore_ellipsis: If `True`, mask out relation bits whose slots
                only matched via `...` wildcards. Defaults to `False`.

        Returns:
            Bitmask of matching relation indexes, or `0` if none match.

        Raises:
            ValueError: If `len(pattern_tuple)` does not match the number of
                intermediate slots.
        """
        return self._query_mask(
            pattern_tuple,
            ellipsis_masks=self._intermediate_ellipsis_masks,
            str_mask_maps=self._intermediate_str_mask_maps,
            initial_mask=self._intermediate_mask,
            ignore_ellipsis=ignore_ellipsis,
        )

    def query_scheme_mask(
        self,
        pattern_tuple: Sequence[Pattern],
        *,
        ignore_ellipsis: bool = False,
    ) -> int:
        """Query relations matching a scheme pattern sequence.

        Args:
            pattern_tuple: Sequence of scheme patterns to match.
            ignore_ellipsis: If `True`, mask out relation bits whose slots
                only matched via `...` wildcards. Defaults to `False`.

        Returns:
            Bitmask of matching relation indexes, or `0` if none match.

        Raises:
            ValueError: If `len(pattern_tuple)` does not match the number of
                scheme slots.
        """
        return self._query_mask(
            pattern_tuple,
            ellipsis_masks=self._scheme_ellipsis_masks,
            str_mask_maps=self._scheme_str_mask_maps,
            initial_mask=self._scheme_mask,
            ignore_ellipsis=ignore_ellipsis,
        )

    @staticmethod
    def _query_mask(
        pattern_tuple: Sequence[Pattern],
        *,
        ellipsis_masks: list[int],
        str_mask_maps: list[dict[Pattern, int]],
        initial_mask: int,
        ignore_ellipsis: bool,
    ) -> int:
        """Compute the matching relation bitmask for `pattern_tuple`.

        Args:
            pattern_tuple: Query pattern sequence aligned to slot indexes.
            ellipsis_masks: Per-slot bitmasks for `...` wildcard entries.
            str_mask_maps: Per-slot mappings from pattern values to relation
                bitmasks.
            initial_mask: Starting bitmask of valid directional relations.
            ignore_ellipsis: If `True`, bitwise-AND the final mask with
                `ellipsis_mask` to exclude wildcard-only matches.

        Returns:
            Bitmask of matching relation indexes, or `0` if no relation
            matches all slots.

        Raises:
            ValueError: If `len(pattern_tuple)` does not match `len(str_mask_maps)`.
        """
        pattern_tuple_length = len(pattern_tuple)
        str_mask_maps_length = len(str_mask_maps)

        if pattern_tuple_length != str_mask_maps_length:
            raise ValueError(
                f"expected pattern tuple length of {str_mask_maps_length}, "
                + f"got {pattern_tuple_length}"
            )

        mask = ellipsis_mask = initial_mask

        for slot, pattern in enumerate(pattern_tuple):
            if pattern is ...:
                ellipsis_mask &= ellipsis_masks[slot]
                continue
            elif pattern not in (pattern_masks := str_mask_maps[slot]):
                return 0

            mask &= pattern_masks[pattern] | ellipsis_masks[slot]

            if mask == 0:
                return 0

        return mask & ellipsis_mask if ignore_ellipsis else mask
