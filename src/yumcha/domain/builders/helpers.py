"""Shared conversion and normalization helpers for building domain specs."""

from __future__ import annotations

import unicodedata
from typing import TYPE_CHECKING

from ..primitives.pattern_tuple import PatternTuple
from ..primitives.relation import Relation
from ..primitives.relations import Relations

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from ..primitives.directives import SchemeDirective
    from ..primitives.pattern import Pattern


def normalize_domains(
    domains: Sequence[AbstractSet[str]],
) -> tuple[frozenset[str], ...]:
    """Normalize each pattern in each character domain to NFD form.

    Args:
        domains: Sequence of character domains, where each domain yields
            pattern strings.

    Returns:
        Tuple of frozen sets containing NFD-normalized pattern strings for each
        domain.
    """
    return tuple(
        frozenset(unicodedata.normalize("NFD", pattern) for pattern in domain)
        for domain in domains
    )


def to_relations(
    relations: Sequence[tuple[SchemeDirective, Sequence[Pattern], Sequence[Pattern]]],
) -> Relations:
    """Convert raw relation tuples into a `Relations` collection.

    Args:
        relations: Sequence of `(directive, intermediate_patterns,
            scheme_patterns)` tuples to wrap as `Relation` objects.

    Returns:
        A `Relations` instance built from the converted `Relation` entries.
    """
    return Relations(
        tuple(
            Relation(
                directive,
                PatternTuple(intermediate_tuple),
                PatternTuple(scheme_tuple),
            )
            for directive, intermediate_tuple, scheme_tuple in relations
        )
    )


def to_pattern_tuples(
    pattern_tuples: Sequence[Sequence[Pattern]],
) -> tuple[PatternTuple, ...]:
    """Convert nested pattern sequences into a tuple of `PatternTuple`s.

    Args:
        pattern_tuples: Sequence of pattern sequences to wrap.

    Returns:
        Tuple of `PatternTuple` instances in input order.
    """
    return tuple(PatternTuple(pattern_tuple) for pattern_tuple in pattern_tuples)
