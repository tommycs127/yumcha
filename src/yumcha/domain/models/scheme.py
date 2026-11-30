"""Scheme domain model representing a compiled transcription or orthographic scheme."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...core.cluster_canonicalizer import ClusterCanonicalizer
    from ...core.pattern_tuple_indexer import PatternTupleIndexer
    from ...core.relation_indexer import RelationIndexer
    from ...core.tokenizer import Tokenizer
    from ..primitives.negative_pattern_tuple import NegativePatternTuple
    from ..primitives.pattern_tuple import PatternTuple
    from ..primitives.relations import Relations
    from ..primitives.representation import Representation, RepresentationConstructor


@dataclass(frozen=True)
class Scheme[Representation_co: Representation]:
    """Immutable compiled specification mapping intermediate and scheme spaces.

    Holds field definitions, index partitions, slot domains, directional
    relations, forward/reverse negative sequences (explicit and implicit),
    canonicalizer, tokenizers, and relation/negation indexers.

    Attributes:
        id: Unique identifier of the scheme specification.
        cls: Constructor used to instantiate scheme representation objects.
        intermediate_fields: Ordered field names for the intermediate layer.
        intermediate_index_partitions: Per-slot index partitions mapping
            intermediate slots to scheme slots.
        intermediate_domains: Per-slot `frozenset` vocabularies for intermediate
            slots.
        fields: Ordered field names for the scheme layer.
        index_partitions: Per-slot index partitions for scheme slots.
        domains: Per-slot `frozenset` vocabularies for scheme slots.
        relations: Relation collection ordered by intermediate pattern tuple
            weight and mask.
        negative_forward_sequences: Forbidden intermediate `PatternTuple`
            sequences.
        negative_reverse_sequences: Forbidden scheme `PatternTuple` sequences.
        implicit_negative_forward_sequences: Implicitly forbidden intermediate
            `NegativePatternTuple` sequences.
        implicit_negative_reverse_sequences: Implicitly forbidden scheme
            `NegativePatternTuple` sequences.
        canonicalizer: `ClusterCanonicalizer` for normalizing scheme strings.
        intermediate_tokenizer: `Tokenizer` for segmenting intermediate strings.
        tokenizer: `Tokenizer` for segmenting scheme strings.
        relation_indexer: `RelationIndexer` over scheme `relations`.
        intermediate_negation_indexer: `PatternTupleIndexer` over forward
            negative sequences.
        negation_indexer: `PatternTupleIndexer` over reverse negative sequences.
    """

    id: str
    cls: RepresentationConstructor[Representation_co]

    intermediate_fields: tuple[str, ...]
    intermediate_index_partitions: tuple[frozenset[int], ...]
    intermediate_domains: tuple[frozenset[str], ...]

    fields: tuple[str, ...]
    index_partitions: tuple[frozenset[int], ...]
    domains: tuple[frozenset[str], ...]

    relations: Relations

    negative_forward_sequences: tuple[PatternTuple, ...]
    negative_reverse_sequences: tuple[PatternTuple, ...]

    implicit_negative_forward_sequences: tuple[NegativePatternTuple, ...]
    implicit_negative_reverse_sequences: tuple[NegativePatternTuple, ...]

    canonicalizer: ClusterCanonicalizer

    intermediate_tokenizer: Tokenizer
    tokenizer: Tokenizer

    relation_indexer: RelationIndexer

    intermediate_negation_indexer: PatternTupleIndexer
    negation_indexer: PatternTupleIndexer
