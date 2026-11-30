"""Low-level file and stream reader utilities for TSV format input."""

from __future__ import annotations

import csv
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import IO


def read(
    source: str | Path | Traversable | IO[str],
    *,
    encoding: str = "utf-8",
    newline: str = "",
) -> tuple[list[str], list[list[str]]]:
    """Read a TSV file path, `Traversable` resource, or text stream into rows.

    Strips inline `#` comments and trailing text on a line, skipping blank or
    comment-only lines before splitting the first non-empty row into headers and
    remaining rows into data.

    Args:
        source: File path, `Traversable` resource, or readable text stream.
        encoding: Character encoding used when opening file paths or
            `Traversable` resources. Defaults to `"utf-8"`.
        newline: Newline mode passed to `open` when `source` is a `str` or
            `Path`. Defaults to `""`.

    Returns:
        Tuple of `(headers, data)` where `headers` is the first non-empty row
        and `data` contains all subsequent non-empty rows.

    Raises:
        ValueError: If `source` contains no non-empty rows after comment
            stripping.
    """

    def _clean_row(row: list[str]) -> list[str]:
        """Strip `#` comments and trailing whitespace at the comment boundary.

        Args:
            row: Raw list of cell strings parsed from a single TSV line.

        Returns:
            List of cell strings up to and including the stripped content
            before the first `#` character, if any.
        """
        cleaned_cells: list[str] = []

        for cell in row:
            if "#" in cell:
                content = cell.split("#", 1)[0].rstrip()
                cleaned_cells.append(content)
                break
            cleaned_cells.append(cell)

        return cleaned_cells

    def _parse_stream(stream: IO[str]) -> tuple[list[str], list[list[str]]]:
        """Parse tab-delimited lines from a text stream into headers and data.

        Args:
            stream: Readable text stream positioned at the start of TSV input.

        Returns:
            Tuple of `(headers, data)` extracted from non-empty cleaned rows.

        Raises:
            ValueError: If no non-empty rows remain in `stream`.
        """
        tsv_reader = csv.reader(stream, delimiter="\t")

        clean_rows: list[list[str]] = []

        for row in tsv_reader:
            if not row:
                continue

            if cleaned := _clean_row(row):
                clean_rows.append(cleaned)

        if not clean_rows:
            raise ValueError("empty file")

        return clean_rows[0], clean_rows[1:]

    if isinstance(source, (str, Path)):
        with open(source, mode="r", encoding=encoding, newline=newline) as file:
            return _parse_stream(file)

    if isinstance(source, Traversable):
        with source.open(mode="r", encoding=encoding) as file:
            return _parse_stream(file)

    return _parse_stream(source)
