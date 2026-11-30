"""Phonological domain model representing a compiled phonology specification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...core.cluster_canonicalizer import ClusterCanonicalizer
    from ...core.pattern_tuple_indexer import PatternTupleIndexer
    from ...core.tokenizer import Tokenizer
    from ..primitives.pattern_tuple import PatternTuple
    from ..primitives.representation import Representation


@dataclass(frozen=True)
class Phonology[Representation_co: Representation]:
    """Immutable compiled specification of a phonological system.

    Holds the feature representation class, slot field names, required and
    optional slot domains, combined total domains, negative pattern constraints,
    cluster canonicalizer, learned tokenizer, and negative pattern indexer.

    Attributes:
        id: Unique identifier of the phonology specification.
        cls: `Representation` subclass used to instantiate parsed feature tuples.
        fields: Ordered feature field names corresponding to each slot.
        required_domains: Per-slot `frozenset` vocabularies of obligatory values.
        optional_domains: Per-slot `frozenset` vocabularies of optional values.
        total_domains: Per-slot `frozenset` vocabularies combining required and
            optional values.
        negative_pattern_tuples: Tuple of forbidden `PatternTuple` constraints.
        canonicalizer: `ClusterCanonicalizer` used to normalize input strings.
        tokenizer: `Tokenizer` trained on the phonology's slot domains.
        negation_indexer: `PatternTupleIndexer` over `negative_pattern_tuples`.
    """

    id: str
    cls: type[Representation_co]
    fields: tuple[str, ...]
    required_domains: tuple[frozenset[str], ...]
    optional_domains: tuple[frozenset[str], ...]
    total_domains: tuple[frozenset[str], ...]
    negative_pattern_tuples: tuple[PatternTuple, ...]
    canonicalizer: ClusterCanonicalizer
    tokenizer: Tokenizer
    negation_indexer: PatternTupleIndexer
