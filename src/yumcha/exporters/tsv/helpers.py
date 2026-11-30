"""Utility helper functions for string manipulation and combination joining."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

EMPTY_STR: str = ""
join_str = str.join


def join_combination(combination: Sequence[str]) -> str:
    """Joins a sequence of string tokens into a single combined string.

    Args:
        combination: A sequence of string components to be concatenated.

    Returns:
        The concatenated string result.
    """
    return join_str(EMPTY_STR, combination)
