"""Data specification models for scheme relations.

Provides dataclasses representing mappings between intermediate and scheme pattern tuples.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .directives.scheme import SchemeDirective
    from .pattern import Pattern
    from .pattern_tuple import PatternTuple


type RawRelation = tuple[SchemeDirective, Sequence[Pattern], Sequence[Pattern]]


@dataclass(frozen=True, slots=True)
class Relation:
    """Represents a directional or bidirectional mapping between
    an intermediate pattern tuple and a scheme pattern tuple.

    Attributes:
        intermediate_pattern_tuple: Pattern tuple corresponding to the intermediate scheme slots.
        scheme_pattern_tuple: Pattern tuple corresponding to the scheme slots.
    """

    directive: SchemeDirective
    intermediate_pattern_tuple: PatternTuple
    scheme_pattern_tuple: PatternTuple
