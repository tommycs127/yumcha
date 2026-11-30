"""Assemble compiled `Phonology` instances and indexers from raw phonology data."""

from __future__ import annotations

from dataclasses import make_dataclass
from typing import TYPE_CHECKING

from ...core.cluster_canonicalizer import ClusterCanonicalizer
from ...core.pattern_tuple_indexer import PatternTupleIndexer
from ...core.tokenizer import Tokenizer
from ..models import Phonology
from ..primitives.pattern_tuple import PatternTuple
from ..primitives.representation import PhonologyRepresentation
from .helpers import normalize_domains

if TYPE_CHECKING:
    from ..data_specs import PhonologyData


def build_phonology(data: PhonologyData) -> Phonology[PhonologyRepresentation]:
    """Build a compiled `Phonology` specification from raw phonology data.

    Normalizes required and optional character domains to NFD, combines them
    into total domains, deduplicates negative pattern tuples, trains the
    canonicalizer, tokenizer, and negation indexer, and dynamically generates
    the frozen representation dataclass for the phonology.

    Args:
        data: Source phonology specification container.

    Returns:
        A populated `Phonology` instance containing normalized required,
        optional, and total domains, deduplicated negative pattern tuples,
        canonicalizer, tokenizer, negation indexer, and a generated
        representation dataclass.

    Raises:
        ValueError: If `data.id` is empty or not a valid Python identifier.
    """

    id = data.id
    fields = tuple(data.fields)
    required_domains = normalize_domains(data.required_domains)
    optional_domains = normalize_domains(data.optional_domains)
    total_domains = tuple(
        required | optional
        for required, optional in zip(required_domains, optional_domains)
    )

    negative_pattern_tuples = tuple(
        dict.fromkeys(
            PatternTuple(negative_constraint)
            for negative_constraint in data.negative_pattern_tuples
        )
    )

    canonicalizer = ClusterCanonicalizer()
    canonicalizer.learn(total_domains)

    tokenizer = Tokenizer()
    tokenizer.learn_domains(total_domains)

    negation_indexer = PatternTupleIndexer(negative_pattern_tuples)

    class_name = "".join(word.capitalize() for word in data.id.split("_"))
    class_fields = [(field, str) for field in data.fields]

    class_: type[PhonologyRepresentation] = make_dataclass(
        class_name,
        class_fields,
        bases=(PhonologyRepresentation,),
        frozen=True,
        slots=True,
    )

    return Phonology(
        id,
        class_,
        fields,
        required_domains,
        optional_domains,
        total_domains,
        negative_pattern_tuples,
        canonicalizer,
        tokenizer,
        negation_indexer,
    )
