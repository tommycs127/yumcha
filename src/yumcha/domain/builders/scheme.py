"""Assemble compiled `Scheme` instances and indexers from raw scheme data."""

from __future__ import annotations

from dataclasses import InitVar, make_dataclass
from typing import TYPE_CHECKING

from ...core.cluster_canonicalizer import ClusterCanonicalizer
from ...core.pattern_tuple_indexer import PatternTupleIndexer
from ...core.relation_indexer import RelationIndexer
from ...core.tokenizer import Tokenizer
from ...utils.collections import freeze_sets
from ..models import Scheme
from ..primitives.representation import SchemeRepresentation
from .helpers import normalize_domains, to_pattern_tuples, to_relations
from .precomputation import (
    get_implicit_negative_forward_sequences,
    get_implicit_negative_reverse_sequences,
)

if TYPE_CHECKING:
    from ..data_specs import SchemeData
    from ..primitives.representation import Representation, RepresentationConstructor


def build_scheme(data: SchemeData) -> Scheme[SchemeRepresentation]:
    """Build a compiled `Scheme` specification from raw scheme data.

    Normalizes intermediate and scheme character domains to NFD, constructs and
    weight-sorts relations, initializes indexers, tokenizers, and canonicalizer,
    computes implicit negative sequences, and dynamically generates the frozen
    representation dataclass for the scheme.

    Args:
        data: Source scheme specification container.

    Returns:
        A populated `Scheme` instance containing frozen domains, sorted
        relations, explicit and implicit negative sequences, tokenizers,
        indexers, canonicalizer, and a generated representation class.

    Raises:
        ValueError: If `data.id` is empty or not a valid Python identifier.
    """
    if not ((id_ := data.id) and id_.isidentifier()):
        raise ValueError("scheme ID must be a non-empty valid Python identifier")

    intermediate_fields = tuple(data.intermediate_fields)
    intermediate_index_partitions = freeze_sets(data.intermediate_index_partitions)
    intermediate_domains = normalize_domains(data.intermediate_domains)

    scheme_fields = tuple(data.fields)
    scheme_index_partitions = freeze_sets(data.index_partitions)
    scheme_domains = normalize_domains(data.domains)

    relations_bidirectional = to_relations(data.bidirectional_relations)
    relations_forward = to_relations(data.forward_relations)
    relations_reverse = to_relations(data.reverse_relations)

    all_relations = relations_bidirectional + relations_forward + relations_reverse
    sorted_relations = all_relations.sort_by_weight()

    relation_indexer = RelationIndexer(
        sorted_relations,
        intermediate_index_partitions,
        scheme_index_partitions,
    )

    canonicalizer = ClusterCanonicalizer()
    canonicalizer.learn(scheme_domains)

    intermediate_tokenizer = Tokenizer()
    intermediate_tokenizer.learn_domains(intermediate_domains)

    tokenizer = Tokenizer()
    tokenizer.learn_domains(scheme_domains)

    negative_forward_sequences = to_pattern_tuples(data.negative_forward_sequences)
    negative_reverse_sequences = to_pattern_tuples(data.negative_reverse_sequences)

    implicit_negative_forward_sequences = get_implicit_negative_forward_sequences(
        relations=sorted_relations,
        relation_indexer=relation_indexer,
    )
    implicit_negative_reverse_sequences = get_implicit_negative_reverse_sequences(
        relations=sorted_relations,
        relation_indexer=relation_indexer,
    )

    intermediate_negation_indexer = PatternTupleIndexer(
        negative_forward_sequences + implicit_negative_forward_sequences
    )
    negation_indexer = PatternTupleIndexer(
        negative_reverse_sequences + implicit_negative_reverse_sequences
    )

    class_name = "".join(s.capitalize() for s in id_.split("_"))
    class_fields = [
        (field_name, InitVar[str], "")
        if field_name.startswith("_")
        else (field_name, str)
        for field_name in scheme_fields
    ]

    class_: RepresentationConstructor[Representation] = make_dataclass(
        class_name,
        class_fields,
        bases=(SchemeRepresentation,),
        frozen=True,
        slots=True,
    )

    return Scheme(
        id_,
        class_,
        intermediate_fields,
        intermediate_index_partitions,
        intermediate_domains,
        scheme_fields,
        scheme_index_partitions,
        scheme_domains,
        sorted_relations,
        negative_forward_sequences,
        negative_reverse_sequences,
        implicit_negative_forward_sequences,
        implicit_negative_reverse_sequences,
        canonicalizer,
        intermediate_tokenizer,
        tokenizer,
        relation_indexer,
        intermediate_negation_indexer,
        negation_indexer,
    )
