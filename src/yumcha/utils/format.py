"""String formatting helpers for human-readable lists."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Literal


def format_list(
    items: Sequence[str],
    *,
    conjunction: Literal["and", "or"] = "or",
    quote: str = "'",
) -> str:
    """Format a sequence of strings into a human-readable list.

    Args:
        items: Sequence of strings to format.
        conjunction: Conjunction placed before the final item (`"or"` or
            `"and"`). Defaults to `"or"`.
        quote: Delimiter placed around each item. Defaults to `"'"`.

    Returns:
        Formatted string with quoted items joined by commas and
        `conjunction`, or an empty string if `items` is empty.
    """
    quoted = [f"{quote}{item}{quote}" for item in items]

    if not quoted:
        return ""
    if len(quoted) == 1:
        return quoted[0]
    if len(quoted) == 2:
        return f" {conjunction} ".join(quoted)

    return f"{', '.join(quoted[:-1])}, {conjunction} {quoted[-1]}"


def tabulate(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    padding: int = 1,
) -> str:
    """Formats tabular data into an ASCII string table with auto-sized columns.

    Calculates the maximum string length for each column across both headers
    and data rows, then builds an aligned ASCII grid with horizontal and
    vertical borders. Missing cells in jagged rows are safely padded with
    empty spaces.

    Args:
        headers: A sequence of column titles (e.g., list or tuple). Pass an
            empty sequence (like `[]` or `()`) to draw a headerless table.
        rows: A sequence of sequences representing each row of data. Elements
            can be of any type that supports `str()` conversion.
        padding: Number of space characters added to both the left and right
            sides of each cell's content. Defaults to 1.

    Returns:
        A formatted multi-line string representing the ASCII table. Returns an
        empty string if both `headers` and `rows` are empty.

    Raises:
        ValueError: If `padding` is less than 0.

    Example:
        >>> headers = ("Name", "Score")
        >>> rows = [("Alice", 95), ("Bob", 82)]
        >>> print(draw_table(headers, rows))
        +-------+-------+
        | Name  | Score |
        +=======+=======+
        | Alice | 95    |
        | Bob   | 82    |
        +-------+-------+
    """
    if padding < 0:
        raise ValueError("padding must be a non-negative integer.")

    if not headers and not rows:
        return ""

    # Combine headers and rows to find the max width for every column
    all_data: list[Sequence[str]] = [headers, *rows] if headers else list(rows)

    if (num_cols := max((len(row) for row in all_data), default=0)) == 0:
        return ""

    # Calculate max text length per column
    col_widths = [0] * num_cols

    for row in all_data:
        for idx, cell in enumerate(row):
            col_widths[idx] = max(col_widths[idx], len(str(cell)))

    # Helper to build horizontal divider lines (e.g., +-------+-----+)
    def make_border(char: str = "-") -> str:
        segments = [char * (width + padding * 2) for width in col_widths]
        return "+" + "+".join(segments) + "+"

    # Helper to format a single data row (e.g., | Alice | 95    |)
    def format_row(row: Sequence[str]) -> str:
        cells = []
        append_cell = cells.append

        pad_str = " " * padding

        for idx in range(num_cols):
            val = str(row[idx]) if idx < len(row) else ""
            append_cell(f"{pad_str}{val:<{col_widths[idx]}}{pad_str}")

        return "|" + "|".join(cells) + "|"

    # Assemble the table parts
    lines = [make_border("-")]
    append_line = lines.append

    if headers:
        append_line(format_row(headers))
        append_line(make_border("="))

    for row in rows:
        append_line(format_row(row))

    append_line(make_border("-"))

    return "\n".join(lines)
