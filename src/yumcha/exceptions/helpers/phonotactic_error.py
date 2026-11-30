"""Helpers for formatting violated phonotactic constraints and `PhonotacticError`s."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from ...utils.bit import iterate_bits
from .. import PhonotacticError

if TYPE_CHECKING:
    from ...domain.primitives.pattern_tuple import PatternTuple


def get_violated_constraint(
    *,
    phonotactic_constraints: Sequence[PatternTuple],
    non_phonotactic_mask: int,
) -> PatternTuple:
    """Return the first violated phonotactic constraint indicated by `negation_indexes`.

    Args:
        phonotactic_constraints: Ordered sequence of phonotactic constraint tuples.
        non_phonotactic_mask: Positive integer bitmask whose set bits identify
            violated constraint indexes.

    Returns:
        The `PatternTuple` corresponding to the lowest set bit in `negation_indexes`.
    """
    return phonotactic_constraints[next(iterate_bits(non_phonotactic_mask))]


def get_formatted_violated_constraint(
    *,
    phonotactic_constraints: Sequence[PatternTuple],
    non_phonotactic_mask: int,
) -> str:
    """Format the first violated phonotactic constraint for error messages.

    Args:
        phonotactic_constraints: Ordered sequence of phonotactic constraint tuples.
        non_phonotactic_mask: Positive integer bitmask whose set bits identify
            violated constraint indexes.

    Returns:
        The `debug_str` representation of the first violated constraint tuple.
    """
    return get_violated_constraint(
        phonotactic_constraints=phonotactic_constraints,
        non_phonotactic_mask=non_phonotactic_mask,
    ).debug_str


def build_phonotactic_error(
    string: str,
    *,
    type_: Literal[
        "intermediate",
        "scheme",
        "roundtripped intermediate",
        "roundtripped scheme",
    ],
    phonotactic_constraints: Sequence[PatternTuple],
    non_phonotactic_mask: int,
) -> PhonotacticError:
    """Construct a `PhonotacticError` describing a violated phonotactic constraint.

    Args:
        string: Input or round-tripped string that violated a constraint.
        type_: Label identifying which stage string failed validation.
        phonotactic_constraints: Ordered sequence of phonotactic constraint tuples.
        non_phonotactic_mask: Positive integer bitmask whose set bits identify
            violated constraint indexes.

    Returns:
        A `PhonotacticError` describing the stage, string, and first violated
        constraint.

    Raises:
        ValueError: If `non_phonotactic_mask` is not a positive integer.
    """
    if (
        not isinstance(non_phonotactic_mask, int)
        or isinstance(non_phonotactic_mask, bool)
        or non_phonotactic_mask <= 0
    ):
        raise ValueError(
            "expected non_phonotactic_mask to be a positive integer, "
            f"got {non_phonotactic_mask!r}"
        )

    violated = get_formatted_violated_constraint(
        phonotactic_constraints=phonotactic_constraints,
        non_phonotactic_mask=non_phonotactic_mask,
    )
    return PhonotacticError(
        f"{type_} string {string!r} violates phonotactic constraint: {violated}"
    )
