"""Helpers for formatting ambiguity resolution hints and `AmbiguityError` instances."""

from __future__ import annotations

from collections.abc import Sequence
from functools import reduce
from operator import ior
from typing import TYPE_CHECKING

from ...domain.primitives.relation_partition import RelationPartition
from .. import AmbiguityError

if TYPE_CHECKING:
    from ...domain.primitives.relations import Relations


def get_formatted_ambiguity_resolutions(
    *,
    relations: Relations,
    masks: Sequence[int],
) -> str:
    """Build TSV resolution rows for each ambiguous match mask.

    Identifies bit positions shared across every mask in `masks` as innocent,
    isolates the differing ("problematic") bits per match via XOR, and formats
    each resulting partition as a tab-separated directive, intermediate pattern,
    and scheme pattern row.

    Args:
        relations: Relation collection used to extract partitions for each
            problematic bitmask.
        masks: Non-empty sequence of relation bitmasks corresponding to
            ambiguous matches.

    Returns:
        Newline-joined TSV resolution rows, or an empty string if `masks` is
        empty.
    """
    if not masks:
        return ""

    innocent_mask = ~reduce(ior, (~mask for mask in masks))
    problematic_masks: list[int] = [mask ^ innocent_mask for mask in masks]

    resolutions: list[str] = []
    append_resolution = resolutions.append

    for problematic_mask in problematic_masks:
        partition = RelationPartition(relations.extract_by_mask(problematic_mask))
        intermediate_pattern_tuple = partition.reduced_intermediate_pattern_tuple
        scheme_pattern_tuple = partition.reduced_scheme_pattern_tuple

        append_resolution(
            f"x{partition.overarching_directive.value}\t"
            + f"{intermediate_pattern_tuple.tsv}\t"
            + f"{scheme_pattern_tuple.tsv}"
        )

    return "\n".join(resolutions)


def build_ambiguity_error(
    string: str,
    *,
    relations: Relations,
    masks: Sequence[int],
) -> AmbiguityError:
    """Construct an `AmbiguityError` with actionable source-file suggestions.

    Args:
        string: Input string that produced multiple matches.
        relations: Relation collection used to build resolution suggestions.
        masks: Relation bitmasks for the matched candidates.

    Returns:
        An `AmbiguityError` instance containing the match summary and any
        formatted TSV suggestions.
    """
    message = f"multiple matches found for string {string!r}"

    if formatted_resolutions := get_formatted_ambiguity_resolutions(
        relations=relations,
        masks=masks,
    ):
        message = (
            f"{message}.\n"
            + "To resolve this, add the unintended row(s) below to the source file:\n"
            + formatted_resolutions
        )

    return AmbiguityError(message)
