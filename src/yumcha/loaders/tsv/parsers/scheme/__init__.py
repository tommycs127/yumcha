"""Parser entry point for constructing `SchemeData` from tabular rows."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .....domain.data_specs.scheme import SchemeData
from .data import parse_data
from .headers import parse_first_row

if TYPE_CHECKING:
    from collections.abc import Sequence


def parse_scheme(
    id: str,
    first_row: Sequence[str],
    data: Sequence[Sequence[str]],
) -> SchemeData:
    """Parse header and body rows into a validated `SchemeData` instance.

    Args:
        id: Identifier assigned to the parsed scheme.
        first_row: Header row defining intermediate and scheme field names and
            index partitions.
        data: Body rows containing domain values, directional relation tuples,
            and negative sequence mappings.

    Returns:
        Constructed `SchemeData` containing parsed fields, partitions,
        domains, relations, and negative sequences.
    """
    (
        intermediate_fields,
        intermediate_index_partitions,
        scheme_fields,
        scheme_index_partitions,
    ) = parse_first_row(first_row)

    (
        intermediate_domains,
        scheme_domains,
        bidirectional_relations,
        forward_relations,
        reverse_relations,
        negative_forward_sequences,
        negative_reverse_sequences,
    ) = parse_data(
        data,
        intermediate_index_partitions,
        scheme_index_partitions,
    )

    return SchemeData(
        id,
        intermediate_fields,
        intermediate_index_partitions,
        intermediate_domains,
        scheme_fields,
        scheme_index_partitions,
        scheme_domains,
        bidirectional_relations,
        forward_relations,
        reverse_relations,
        negative_forward_sequences,
        negative_reverse_sequences,
    )
