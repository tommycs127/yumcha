"""Parser for compiling phonology specifications from raw tabular header and data rows."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from ....domain.data_specs import PhonologyData
from ....domain.primitives.directives import PhonologyDirective
from ....utils.format import format_list
from ....utils.text import parse_data_cell

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ....domain.primitives.pattern import Pattern


def parse_phonology(
    id: str,
    headers: Sequence[str],
    data: Sequence[Sequence[str]],
) -> PhonologyData:
    """Parse header and body rows into a validated `PhonologyData` instance.

    Args:
        id: Identifier of the phonology specification or language.
        headers: Header row containing the directive column cell followed by
            intermediate slot field names.
        data: Body rows defining required/optional slot values and invalid
            pattern constraints.

    Returns:
        A `PhonologyData` instance populated with fields, required and optional
        slot domains, and negative constraints.
    """
    fields = _parse_headers(headers)
    (
        required_domains,
        optional_domains,
        negative_constraints,
    ) = _parse_data(data, len(headers))

    return PhonologyData(
        id,
        fields,
        tuple(required_domains),
        tuple(optional_domains),
        tuple(negative_constraints),
    )


def _parse_headers(
    headers: Sequence[str],
) -> tuple[str, ...]:
    """Extract and validate intermediate feature field names from header cells.

    Ignores `headers[0]` (the directive column), strips whitespace from remaining
    cells, and checks that fields are non-empty, unique, and valid identifiers.

    Args:
        headers: Header row cells starting with the directive column.

    Returns:
        Tuple of validated intermediate field names.

    Raises:
        ValueError: If any field name is empty, duplicated, or not a valid
            Python identifier.
    """
    fields = tuple(s.strip() for s in headers[1:])
    fields_dict = {s: idx for idx, s in enumerate(fields)}

    if "" in fields_dict:
        raise ValueError("intermediate fields cannot be empty")

    if len(fields) != len(fields_dict):
        counts = Counter(fields)
        duplicates = [field for field, count in counts.items() if count > 1]
        raise ValueError(
            f"duplicated intermediate fields: {format_list(duplicates, conjunction='and')}"
        )

    for slot, field in enumerate(fields):
        if not field.isidentifier():
            raise ValueError(
                f"header {field!r} (slot {slot}) must be a valid identifier"
            )

    return fields


def _parse_data(
    data: Sequence[Sequence[str]],
    expected_columns_length: int,
) -> tuple[
    list[set[str]],
    list[set[str]],
    list[Sequence[Pattern]],
]:
    """Parse phonology data rows into required/optional domains and negatives.

    Args:
        data: Body rows following the header row.
        expected_columns_length: Total expected column count per non-empty row,
            including the directive column.

    Returns:
        Tuple of `(required_domains, optional_domains, negative_constraints)`.

    Raises:
        ValueError: If a row has an unexpected column count, an unknown
            directive, or a required/optional row without a non-ellipsis value.
    """
    pattern_tuple_length = expected_columns_length - 1

    required_domains: list[set[str]] = [set() for _ in range(pattern_tuple_length)]
    optional_domains: list[set[str]] = [set() for _ in range(pattern_tuple_length)]
    negative_constraints: list[Sequence[Pattern]] = []

    expected_directives = [member.value for member in PhonologyDirective]

    for line_number, row in enumerate(data, start=2):
        if (columns_length := len(row)) == 0:
            continue

        if columns_length != expected_columns_length:
            raise ValueError(
                f"malformed data at line {line_number}: "
                + f"expected columns length of {expected_columns_length}, "
                + f"got {columns_length}"
            )

        try:
            row_directive = PhonologyDirective(row[0])
        except ValueError as e:
            raise ValueError(
                f"malformed data at line {line_number}: "
                + f"expected {format_list(expected_directives)}, "
                + f"got {row[0]!r}"
            ) from e

        if row_directive is PhonologyDirective.INVALID:
            invalid_pattern_tuple = tuple(map(parse_data_cell, row[1:]))
            negative_constraints.append(invalid_pattern_tuple)
            continue

        parsed_cells = (
            (idx, parsed_cell)
            for idx, cell in enumerate(row[1:])
            if (parsed_cell := cell.strip()) != "..."
        )

        if (row_intermediate := next(parsed_cells, None)) is None:
            raise ValueError(
                f"invalid data at line {line_number}: expected one non-ellipsis string"
            )

        row_slot_idx, row_string = row_intermediate

        if row_directive is PhonologyDirective.REQUIRED:
            required_domains[row_slot_idx].add(row_string)
        else:
            optional_domains[row_slot_idx].add(row_string)

    return required_domains, optional_domains, negative_constraints
