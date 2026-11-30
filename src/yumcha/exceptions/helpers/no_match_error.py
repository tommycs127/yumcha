"""Helpers for building "Did you mean" suggestions and `NoMatchError` instances."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from ...utils.bit import iterate_bits
from ...utils.format import format_list
from .. import NoMatchError

if TYPE_CHECKING:
    from ...domain.primitives.negative_pattern_tuple import NegativePatternTuple
    from ...domain.primitives.pattern_tuple import PatternTuple


def get_suggestions(
    *,
    suggestion_indexes_map: dict[PatternTuple, int],
    implicit_negation_sequences: Sequence[NegativePatternTuple],
) -> list[PatternTuple]:
    """Collect deduplicated candidate suggestions from implicit negation bitmasks.

    Iterates over each candidate pattern tuple and its set bit indexes,
    generating suggestions from the corresponding `NegativePatternTuple` entries
    while preserving first-seen order.

    Args:
        suggestion_indexes_map: Mapping from candidate `PatternTuple` keys to
            bitmasks of matching `implicit_negation_sequences` indexes.
        implicit_negation_sequences: Sequence of `NegativePatternTuple` objects
            capable of producing replacement suggestions.

    Returns:
        Deduplicated list of suggested `PatternTuple` instances in discovery
        order.
    """
    if not suggestion_indexes_map:
        return []

    suggestions: list[PatternTuple] = [
        suggestion
        for suggestion_key, suggestion_indexes in suggestion_indexes_map.items()
        for idx in iterate_bits(suggestion_indexes)
        if (suggestion := implicit_negation_sequences[idx].suggest(suggestion_key))
        is not None
    ]

    return list(dict.fromkeys(suggestions))


def get_formatted_suggestions(
    *,
    suggestion_indexes_map: dict[PatternTuple, int],
    implicit_negation_sequences: Sequence[NegativePatternTuple],
) -> str:
    """Format candidate suggestions as a comma-separated string.

    Args:
        suggestion_indexes_map: Mapping from candidate `PatternTuple` keys to
            bitmasks of matching `implicit_negation_sequences` indexes.
        implicit_negation_sequences: Sequence of `NegativePatternTuple` objects
            used to generate suggestions.

    Returns:
        Comma-separated `repr` strings of suggested pattern representations, or
        an empty string if no suggestions are generated.
    """
    suggestions = [
        suggestion.to_string()
        for suggestion in get_suggestions(
            suggestion_indexes_map=suggestion_indexes_map,
            implicit_negation_sequences=implicit_negation_sequences,
        )
    ]
    return format_list(suggestions)


def build_no_match_error(
    string: str,
    *,
    suggestion_indexes_map: dict[PatternTuple, int],
    implicit_negation_sequences: Sequence[NegativePatternTuple],
) -> NoMatchError:
    """Construct a `NoMatchError` with optional "Did you mean" suggestions.

    Args:
        string: Input string that failed to match.
        suggestion_indexes_map: Mapping from candidate `PatternTuple` keys to
            bitmasks of matching `implicit_negation_sequences` indexes.
        implicit_negation_sequences: Sequence of `NegativePatternTuple` objects
            used to generate suggestions.

    Returns:
        A `NoMatchError` instance including formatted suggestions when available.
    """
    message = f"no match found for string {string!r}"

    if formatted_suggestions := get_formatted_suggestions(
        suggestion_indexes_map=suggestion_indexes_map,
        implicit_negation_sequences=implicit_negation_sequences,
    ):
        message = f"{message}. Did you mean: {formatted_suggestions}?"

    return NoMatchError(message)
