"""Parser for scheme header rows into intermediate and scheme fields and partitions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .....utils.format import format_list
from .....utils.partition import get_inverted_partitions
from ..regex import SCHEME_HEADER_RE

if TYPE_CHECKING:
    from collections.abc import Sequence


def parse_first_row(
    first_row: Sequence[str],
) -> tuple[
    list[str],
    list[set[int]],
    list[str],
    list[set[int]],
]:
    """Parse the first header row into intermediate and scheme fields and partitions.

    Args:
        first_row: Header row where `first_row[0]` is the directive column cell
            and remaining cells define intermediate and scheme fields.

    Returns:
        Tuple of `(intermediate_fields, intermediate_index_partitions,
        scheme_fields, scheme_index_partitions)`.

    Raises:
        ValueError: If intermediate or scheme headers are missing or violate
            naming, uniqueness, or partition coverage rules.
    """
    _, headers = first_row[0], first_row[1:]
    headers_split_index = _get_headers_split_index(headers)

    if headers_split_index < 1:
        raise ValueError(
            "invalid header layout: "
            + "must have at least one intermediate header cell "
            + "before scheme definitions begin"
        )

    if headers_split_index == len(headers):
        raise ValueError(
            "invalid header layout: at least one scheme field must be present "
            + "(e.g. 'initial=initial' at the first column of scheme headers)"
        )

    return _parse_headers(headers, headers_split_index)


def _get_headers_split_index(headers: Sequence[str]) -> int:
    """Find the column index in `headers` where scheme field definitions begin.

    Args:
        headers: Header cell strings following the directive column.

    Returns:
        Zero-based index of the first scheme definition header, or
        `len(headers)` if none match.
    """
    return next(
        (
            idx
            for idx, header in enumerate(headers)
            if SCHEME_HEADER_RE.fullmatch(header.strip())
        ),
        len(headers),
    )


def _parse_headers(
    headers: Sequence[str],
    headers_split_index: int,
) -> tuple[
    list[str],
    list[set[int]],
    list[str],
    list[set[int]],
]:
    """Parse intermediate and scheme header slices and compute inverted partitions.

    Args:
        headers: Header cell strings following the directive column.
        headers_split_index: Index separating intermediate headers from scheme
            headers.

    Returns:
        Tuple of `(intermediate_fields, intermediate_index_partitions,
        scheme_fields, scheme_index_partitions)`.
    """
    intermediate_fields = _parse_intermediate_headers(headers[:headers_split_index])
    scheme_fields, scheme_index_partitions = _parse_scheme_headers(
        headers[headers_split_index:],
        intermediate_fields,
    )
    intermediate_index_partitions = get_inverted_partitions(scheme_index_partitions)

    return (
        intermediate_fields,
        intermediate_index_partitions,
        scheme_fields,
        scheme_index_partitions,
    )


def _parse_intermediate_headers(intermediate_headers: Sequence[str]) -> list[str]:
    """Validate and collect unique intermediate slot identifiers.

    Args:
        intermediate_headers: Header cells for intermediate slots.

    Returns:
        Ordered list of validated intermediate field identifiers.

    Raises:
        ValueError: If a header is not a valid Python identifier or is
            duplicated.
    """
    intermediate_fields: list[str] = []
    seen_intermediate_fields: set[str] = set()

    for slot, intermediate_field in enumerate(intermediate_headers):
        if not intermediate_field.isidentifier():
            raise ValueError(
                f"intermediate field {intermediate_field!r} (slot {slot}) "
                + "must be a valid identifier"
            )

        if intermediate_field in seen_intermediate_fields:
            raise ValueError(
                f"duplicated intermediate field {intermediate_field} at slot {slot}"
            )

        intermediate_fields.append(intermediate_field)
        seen_intermediate_fields.add(intermediate_field)

    return intermediate_fields


def _parse_scheme_headers(
    scheme_headers: Sequence[str],
    intermediate_fields: Sequence[str],
) -> tuple[
    list[str],
    list[set[int]],
]:
    """Parse scheme field definitions and their related intermediate slot indexes.

    Args:
        scheme_headers: Header cells defining scheme fields and mappings.
        intermediate_fields: Ordered intermediate field names used to resolve
            slot indexes.

    Returns:
        Tuple of `(scheme_fields, index_partitions)` where `index_partitions[i]`
        holds intermediate slot indexes linked to `scheme_fields[i]`.

    Raises:
        ValueError: If syntax is invalid, field names are empty or duplicated,
            referenced intermediate fields do not exist, or any intermediate
            field is omitted across all scheme definitions.
    """
    scheme_fields: list[str] = []
    index_partitions: list[set[int]] = []
    seen_scheme_fields: set[str] = set()

    for slot, scheme_header in enumerate(scheme_headers):
        if scheme_header.count("=") != 1:
            raise ValueError("scheme headers must only have one equal sign ('=')")

        scheme_field, related_intermediate_fields = scheme_header.split("=", 1)
        scheme_field = scheme_field.strip()
        related_intermediate_fields = related_intermediate_fields.strip()

        if not scheme_field:
            raise ValueError(f"empty scheme field at slot {slot}")

        if scheme_field in seen_scheme_fields:
            raise ValueError(f"duplicated scheme field {scheme_field} at slot {slot}")

        if not related_intermediate_fields:
            raise ValueError(
                f"scheme field {scheme_field!r} must specify "
                + "at least one intermediate field"
            )

        index_partition = _parse_scheme_field_index_partition(
            scheme_field,
            related_intermediate_fields,
            intermediate_fields,
        )

        scheme_fields.append(scheme_field)
        index_partitions.append(index_partition)

        seen_scheme_fields.add(scheme_field)

    required_indexes = set(range(len(intermediate_fields)))
    seen_indexes = {idx for indexes in index_partitions for idx in indexes}

    if missing_indexes := required_indexes - seen_indexes:
        missing_intermediate_fields = [
            intermediate_fields[idx] for idx in sorted(missing_indexes)
        ]
        formatted_fields = format_list(missing_intermediate_fields, "and")
        raise ValueError(f"missing fields for scheme definition: {formatted_fields}")

    return scheme_fields, index_partitions


def _parse_scheme_field_index_partition(
    scheme_field: str,
    related_intermediate_fields: str,
    intermediate_fields: Sequence[str],
) -> set[int]:
    """Resolve comma-separated intermediate field names into slot index sets.

    Args:
        scheme_field: Target scheme field name being parsed.
        related_intermediate_fields: Comma-separated intermediate field names.
        intermediate_fields: Ordered intermediate field names for index lookup.

    Returns:
        Set of intermediate slot indexes referenced by `scheme_field`.

    Raises:
        ValueError: If any referenced name is not in `intermediate_fields`.
    """
    intermediate_fields_set = set(intermediate_fields)

    index_partition: list[int] = []

    for intermediate_field in related_intermediate_fields.split(","):
        intermediate_field = intermediate_field.strip()

        if intermediate_field not in intermediate_fields_set:
            raise ValueError(
                f"invalid intermediate field {intermediate_field!r} "
                + f"used for scheme field {scheme_field!r}"
            )

        index_partition.append(intermediate_fields.index(intermediate_field))

    return set(index_partition)
