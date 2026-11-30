"""Coordinates phonological representations and orthographic/romanization schemes.

This module provides the central `Language` class bridging core phonological
representations and external orthographic or romanization schemes. It supports
lexical tokenization, relational parsing, cross-representation conversion,
phonotactic validation, and roundtrip integrity checks.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from types import MappingProxyType
from typing import TYPE_CHECKING

from .domain.primitives.directives import SchemeDirective
from .domain.primitives.negative_pattern_tuple import NegativePatternTuple
from .domain.primitives.pattern_tuple import PatternTuple
from .domain.primitives.relation_partition import (
    CompleteRelationPartition,
    RelationPartition,
    is_complete_partition,
)
from .domain.primitives.representation import PhonologyRepresentation
from .domain.primitives.result import Result
from .exceptions import (
    AmbiguityError,
    PartitionError,
    PhonologyError,
    RoundtripError,
)
from .exceptions.helpers.ambiguity_error import build_ambiguity_error
from .exceptions.helpers.no_match_error import build_no_match_error
from .exceptions.helpers.phonotactic_error import build_phonotactic_error

if TYPE_CHECKING:
    from .domain.models import Phonology, Scheme
    from .domain.primitives.pattern import Pattern
    from .domain.primitives.relations import Relations
    from .domain.primitives.representation import SchemeRepresentation


class Language[PhonologyRepresentationT: PhonologyRepresentation]:
    """Coordinate a phonology specification and its registered schemes.

    Provides APIs for lexical tokenization, relational parsing, and conversion
    between intermediate phonological representations and registered schemes.
    Validates phonotactic constraints and checks roundtrip integrity when
    required by the resolved relation partition.
    """

    def __init__(self, phonology: Phonology[PhonologyRepresentationT]) -> None:
        """Initialize a `Language` instance with a phonology specification.

        Args:
            phonology: Phonology specification defining character sets, domain
                definitions, and phonotactic rules.
        """
        self._phonology: Phonology[PhonologyRepresentationT] = phonology

        self._schemes: dict[str, Scheme[SchemeRepresentation]] = {}
        self._schemes_view: MappingProxyType[str, Scheme[SchemeRepresentation]] = (
            MappingProxyType(self._schemes)
        )

    @property
    def name(self) -> str:
        """Return the identifier of the underlying phonology."""
        return self._phonology.id

    @property
    def phonology(self) -> Phonology[PhonologyRepresentationT]:
        """Return the underlying phonology specification."""
        return self._phonology

    @property
    def schemes(self) -> MappingProxyType[str, Scheme[SchemeRepresentation]]:
        """Return a read-only mapping of registered schemes keyed by ID."""
        return self._schemes_view

    def add_scheme(self, scheme: Scheme[SchemeRepresentation]) -> None:
        """Validate and register a scheme against the active phonology.

        Args:
            scheme: Scheme instance to register.

        Raises:
            KeyError: If a scheme with `scheme.id` is already registered.
            PhonologyError: If `scheme` misses required phonemes or defines
                redundant phonemes outside the phonology's total domains.
        """
        if (scheme_id := scheme.id) in (schemes := self._schemes):
            raise KeyError(
                f"scheme {scheme_id!r} is already registered; "
                + "remove the existing scheme before adding a new one"
            )

        self.validate_scheme_phonology(scheme)

        schemes[scheme_id] = scheme

    def validate_scheme_phonology(self, scheme: Scheme[SchemeRepresentation]) -> None:
        """Validate scheme intermediate domains against phonology domains.

        Args:
            scheme: Scheme instance to validate.

        Raises:
            PhonologyError: If required phonemes are missing for any field or
                unsupported phonemes appear in any scheme intermediate domain.
        """
        phonology = self.phonology

        for idx, (
            phonology_total_domain,
            phonology_required_domain,
            scheme_domain,
        ) in enumerate(
            zip(
                phonology.total_domains,
                phonology.required_domains,
                scheme.intermediate_domains,
            )
        ):
            if missing_charset := phonology_required_domain.difference(scheme_domain):
                raise PhonologyError(
                    f"missing phonemes {sorted(missing_charset)!r} "
                    + f"for field {self.phonology.fields[idx]!r}"
                )

            if redundant_charset := scheme_domain.difference(phonology_total_domain):
                raise PhonologyError(
                    f"redundant phonemes {sorted(redundant_charset)!r} "
                    + f"for field {self.phonology.fields[idx]!r}"
                )

    def get_scheme(self, scheme_id: str) -> Scheme[SchemeRepresentation]:
        """Retrieve a registered scheme by identifier.

        Args:
            scheme_id: Identifier of the registered scheme.

        Returns:
            Registered `Scheme` instance for `scheme_id`.

        Raises:
            KeyError: If no scheme with `scheme_id` is registered.
        """
        try:
            return self._schemes[scheme_id]
        except KeyError as e:
            raise KeyError(f"scheme {scheme_id!r} is not registered") from e

    def tokenize_to_intermediate(
        self,
        string: str,
    ) -> list[PhonologyRepresentationT]:
        """Tokenize an intermediate string into candidate phonology representations.

        Canonicalizes `string` and instantiates each candidate token sequence
        with the phonology representation class without running relation
        solving or phonotactic checks.

        Args:
            string: Input string in intermediate phonological notation.

        Returns:
            Sequence of `PhonologyRepresentation` instances matching `string`.

        Raises:
            NoMatchError: If no valid tokenization is produced.
            TokenizationError: If tokenization is ambiguous.
        """
        phonology = self.phonology
        phonology_cls = phonology.cls
        canonicalized_string = phonology.canonicalizer.canonicalize(string)
        return [
            phonology_cls(*token)
            for token in phonology.tokenizer.tokenize(canonicalized_string)
        ]

    def tokenize_to_scheme(
        self,
        string: str,
        *,
        scheme_id: str,
    ) -> list[SchemeRepresentation]:
        """Tokenize a string into candidate representations for a registered scheme.

        Canonicalizes `string` and instantiates each candidate token sequence
        with the scheme representation class without running relation solving,
        phonotactic checks, or roundtrip validation. Use `parse_to_scheme` for
        full relational parsing.

        Args:
            string: Input string in the target scheme's notation.
            scheme_id: Identifier of the target registered scheme.

        Returns:
            Sequence of `SchemeRepresentation` instances matching `string`.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no valid scheme tokenization is produced.
            TokenizationError: If tokenization is ambiguous.
        """
        scheme = self.get_scheme(scheme_id)
        scheme_cls = scheme.cls
        canonicalized_string = scheme.canonicalizer.canonicalize(string)
        return [
            scheme_cls(*token)
            for token in scheme.tokenizer.tokenize(canonicalized_string)
        ]

    def _resolve_intermediate_input(
        self,
        string: str,
        *,
        phonology: Phonology[PhonologyRepresentationT],
        scheme: Scheme[SchemeRepresentation],
    ) -> CompleteRelationPartition:
        """Resolve and validate intermediate-formatted input against a scheme.

        Resolves `string` via the scheme's intermediate tokenizer and forward
        relation index, checks phonotactic constraints on the reduced
        intermediate tuple, and verifies forward roundtrip consistency when
        `relation_partition.is_roundtrippable` is true.

        Args:
            string: Input string in intermediate phonological notation.
            phonology: Phonology specification for canonicalization and
                phonotactic validation.
            scheme: Scheme providing tokenizers, relations, indexes, and
                roundtrip rules.

        Returns:
            Resolved and validated `CompleteRelationPartition`.

        Raises:
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If the intermediate or roundtripped representation
                violates a phonotactic constraint.
            RoundtripError: If forward roundtrip resolution does not match.
        """
        query_non_phonotactic_mask = phonology.negation_indexer.query
        phonotactic_constraints = phonology.negative_pattern_tuples

        relation_partition = self._resolve(
            string,
            canonicalize_fn=phonology.canonicalizer.canonicalize,
            tokenize_fn=scheme.intermediate_tokenizer.tokenize,
            relations=scheme.relations,
            query_mask_fn=scheme.relation_indexer.query_intermediate_mask,
            negation_query_fn=scheme.intermediate_negation_indexer.query,
            negation_mask_shift=len(scheme.negative_forward_sequences),
            implicit_negation_sequences=scheme.implicit_negative_forward_sequences,
            phonotactic_negation_query_fn=query_non_phonotactic_mask,
        )

        intermediate_pattern_tuple, scheme_pattern_tuple = (
            relation_partition.reduced_intermediate_pattern_tuple,
            relation_partition.reduced_scheme_pattern_tuple,
        )

        if non_phonotactic_mask := query_non_phonotactic_mask(
            intermediate_pattern_tuple
        ):
            raise build_phonotactic_error(
                string,
                type_="intermediate",
                phonotactic_constraints=phonotactic_constraints,
                non_phonotactic_mask=non_phonotactic_mask,
            )

        if relation_partition.is_roundtrippable:
            roundtrip_relation_partition = self._resolve(
                scheme_pattern_tuple.to_string(),
                canonicalize_fn=scheme.canonicalizer.canonicalize,
                tokenize_fn=scheme.tokenizer.tokenize,
                relations=scheme.relations,
                query_mask_fn=scheme.relation_indexer.query_scheme_mask,
                negation_query_fn=scheme.negation_indexer.query,
                negation_mask_shift=len(scheme.negative_reverse_sequences),
                implicit_negation_sequences=scheme.implicit_negative_reverse_sequences,
                phonotactic_negation_query_fn=query_non_phonotactic_mask,
            )

            roundtrip_intermediate_pattern_tuple = (
                roundtrip_relation_partition.reduced_intermediate_pattern_tuple
            )

            if not relation_partition.forward_equal(roundtrip_relation_partition):
                raise RoundtripError(
                    f"expected roundtripped intermediate string to be {string!r}, "
                    + f"got {roundtrip_intermediate_pattern_tuple.to_string()!r}"
                )

            if roundtrip_negation_indexes := query_non_phonotactic_mask(
                roundtrip_intermediate_pattern_tuple
            ):
                raise build_phonotactic_error(
                    string,
                    type_="roundtripped scheme",
                    phonotactic_constraints=phonotactic_constraints,
                    non_phonotactic_mask=roundtrip_negation_indexes,
                )

        return relation_partition

    def _resolve_scheme_input(
        self,
        string: str,
        *,
        phonology: Phonology[PhonologyRepresentationT],
        scheme: Scheme[SchemeRepresentation],
    ) -> CompleteRelationPartition:
        """Resolve and validate scheme-formatted input against a scheme.

        Resolves `string` via the scheme's tokenizer and reverse relation index,
        checks phonotactic constraints on the reduced intermediate tuple, and
        verifies reverse roundtrip consistency when
        `relation_partition.is_roundtrippable` is true.

        Args:
            string: Input string in the scheme's notation.
            phonology: Phonology specification for canonicalization and
                phonotactic validation.
            scheme: Scheme providing tokenizers, relations, indexes, and
                roundtrip rules.

        Returns:
            Resolved and validated `CompleteRelationPartition`.

        Raises:
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If the intermediate or roundtripped representation
                violates a phonotactic constraint.
            RoundtripError: If reverse roundtrip resolution does not match.
        """
        query_phonotactic_indexes = phonology.negation_indexer.query
        phonotactic_constraints = phonology.negative_pattern_tuples

        relation_partition = self._resolve(
            string,
            canonicalize_fn=scheme.canonicalizer.canonicalize,
            tokenize_fn=scheme.tokenizer.tokenize,
            relations=scheme.relations,
            query_mask_fn=scheme.relation_indexer.query_scheme_mask,
            negation_query_fn=scheme.negation_indexer.query,
            negation_mask_shift=len(scheme.negative_reverse_sequences),
            implicit_negation_sequences=scheme.implicit_negative_reverse_sequences,
            phonotactic_negation_query_fn=query_phonotactic_indexes,
        )

        intermediate_pattern_tuple = (
            relation_partition.reduced_intermediate_pattern_tuple
        )

        if negation_indexes := query_phonotactic_indexes(intermediate_pattern_tuple):
            raise build_phonotactic_error(
                string,
                type_="scheme",
                phonotactic_constraints=phonotactic_constraints,
                non_phonotactic_mask=negation_indexes,
            )

        if relation_partition.is_roundtrippable:
            roundtrip_relation_partition = self._resolve(
                intermediate_pattern_tuple.to_string(),
                canonicalize_fn=phonology.canonicalizer.canonicalize,
                tokenize_fn=scheme.intermediate_tokenizer.tokenize,
                relations=scheme.relations,
                query_mask_fn=scheme.relation_indexer.query_intermediate_mask,
                negation_query_fn=scheme.intermediate_negation_indexer.query,
                negation_mask_shift=len(scheme.negative_forward_sequences),
                implicit_negation_sequences=scheme.implicit_negative_forward_sequences,
                phonotactic_negation_query_fn=query_phonotactic_indexes,
            )

            roundtrip_intermediate_pattern_tuple, roundtrip_scheme_pattern_tuple = (
                roundtrip_relation_partition.reduced_intermediate_pattern_tuple,
                roundtrip_relation_partition.reduced_scheme_pattern_tuple,
            )

            if not relation_partition.reverse_equal(roundtrip_relation_partition):
                raise RoundtripError(
                    f"expected roundtripped scheme string to be {string!r}, "
                    + f"got {roundtrip_scheme_pattern_tuple.to_string()!r}"
                )

            if roundtrip_negation_indexes := query_phonotactic_indexes(
                roundtrip_intermediate_pattern_tuple
            ):
                raise build_phonotactic_error(
                    string,
                    type_="roundtripped intermediate",
                    phonotactic_constraints=phonotactic_constraints,
                    non_phonotactic_mask=roundtrip_negation_indexes,
                )

        return relation_partition

    @staticmethod
    def _resolve(
        string: str,
        *,
        canonicalize_fn: Callable[[str], str],
        tokenize_fn: Callable[[str], Iterator[tuple[str, ...]]],
        relations: Relations,
        query_mask_fn: Callable[[Sequence[Pattern]], int],
        negation_query_fn: Callable[[Sequence[Pattern]], int],
        negation_mask_shift: int,
        implicit_negation_sequences: Sequence[NegativePatternTuple],
        phonotactic_negation_query_fn: Callable[[Sequence[Pattern]], int],
    ) -> CompleteRelationPartition:
        """Resolve a string into a unique complete relation partition.

        Canonicalizes `string`, iterates over candidate tokenizations, filters
        negated, incomplete, or non-phonotactic partitions, and records
        implicit negation matches for error suggestions when no partition
        succeeds.

        Args:
            string: Raw input string to resolve.
            canonicalize_fn: Normalizes `string` prior to tokenization.
            tokenize_fn: Yields candidate token tuples for the canonicalized
                string.
            relations: Relation collection used to extract candidate partitions.
            query_mask_fn: Computes the relation index bitmask for a token
                sequence.
            negation_query_fn: Returns a non-zero negation bitmask if a token
                sequence is blocked, or `0` otherwise.
            negation_mask_shift: Right-shift count applied to `negation_mask`
                to extract implicit negation bits.
            implicit_negation_sequences: Negative pattern tuples used to format
                suggestions in `NoMatchError`.
            phonotactic_negation_query_fn: Returns a non-zero bitmask when a
                partition's reduced intermediate tuple is non-phonotactic.

        Returns:
            Unique `CompleteRelationPartition` matching `string`.

        Raises:
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If more than one complete relation partition matches.
        """
        results: list[CompleteRelationPartition] = []
        append_result = results.append

        seen_masks: list[int] = []
        append_mask = seen_masks.append

        suggestion_indexes_map: dict[PatternTuple, int] = defaultdict(int)

        for tokenized in tokenize_fn(canonicalize_fn(string)):
            mask = query_mask_fn(tokenized)

            if negation_mask := negation_query_fn(tokenized):
                if not (implicit_negation_mask := negation_mask >> negation_mask_shift):
                    continue

                suggestion_key = PatternTuple(tokenized)
                suggestion_indexes_map[suggestion_key] |= implicit_negation_mask
                continue

            try:
                relation_partition = RelationPartition(relations.extract_by_mask(mask))
            except PartitionError:
                continue

            if not is_complete_partition(relation_partition):
                continue

            if phonotactic_negation_query_fn(
                relation_partition.reduced_intermediate_pattern_tuple
            ):
                continue

            if results:
                raise build_ambiguity_error(
                    string,
                    relations=relations,
                    masks=seen_masks + [mask],
                )

            append_result(relation_partition)
            append_mask(mask)

        if not results:
            raise build_no_match_error(
                string,
                suggestion_indexes_map=suggestion_indexes_map,
                implicit_negation_sequences=implicit_negation_sequences,
            )

        return results[0]

    def parse_to_intermediate(
        self,
        string: str,
        *,
        scheme_id: str | None = None,
    ) -> PhonologyRepresentationT:
        """Parse an intermediate string into a validated phonology representation.

        Runs relational solving, phonotactic checks, and roundtrip validation
        under `scheme_id`, returning the reduced core phonology representation
        and overarching directive. Scheme constraints may reject inputs that are
        valid against the standalone phonology.

        Args:
            string: Input string in intermediate phonological notation.
            scheme_id: Identifier of the target registered scheme.

        Returns:
            `Result` holding the `PhonologyRepresentation` instance and the
            resolved overarching directive.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If phonotactic constraints are violated.
            RoundtripError: If required roundtrip validation fails.
        """
        phonology = self.phonology
        query_phonotactic_indexes = phonology.negation_indexer.query
        phonotactic_constraints = phonology.negative_pattern_tuples

        if scheme_id is None:
            tokenized_list = self.tokenize_to_intermediate(string)
            tokenized_list_length = len(tokenized_list)

            if tokenized_list_length < 1:
                raise build_no_match_error(
                    string,
                    suggestion_indexes_map={},
                    implicit_negation_sequences=[],
                )
            elif tokenized_list_length > 1:
                raise AmbiguityError(
                    f"multiple combinations found for string {string!r}"
                )

            tokenized = tokenized_list[0]

            if negation_indexes := query_phonotactic_indexes(PatternTuple(tokenized)):
                raise build_phonotactic_error(
                    string,
                    type_="scheme",
                    phonotactic_constraints=phonotactic_constraints,
                    non_phonotactic_mask=negation_indexes,
                )

            return tokenized

        relation_partition = self._resolve_intermediate_input(
            string,
            phonology=phonology,
            scheme=self.get_scheme(scheme_id),
        )

        return phonology.cls(*relation_partition.reduced_intermediate_pattern_tuple)

    def parse_to_scheme(
        self,
        string: str,
        *,
        scheme_id: str,
    ) -> SchemeRepresentation:
        """Parse a scheme string into a validated scheme representation.

        Runs relational solving, phonotactic checks, and roundtrip validation
        under `scheme_id`, returning the reduced scheme representation and
        overarching directive.

        Args:
            string: Input string in the target scheme's notation.
            scheme_id: Identifier of the target registered scheme.

        Returns:
            `Result` holding the `SchemeRepresentation` instance and the
            resolved overarching directive.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If phonotactic constraints are violated.
            RoundtripError: If required roundtrip validation fails.
        """
        relation_partition = self._resolve_scheme_input(
            string,
            phonology=self.phonology,
            scheme=(scheme := self.get_scheme(scheme_id)),
        )

        return scheme.cls(*relation_partition.reduced_scheme_pattern_tuple)

    def convert_to_scheme(self, string: str, *, scheme_id: str) -> Result:
        """Convert an intermediate string into a target scheme representation.

        Args:
            string: Input string in intermediate phonological notation.
            scheme_id: Identifier of the target registered scheme.

        Returns:
            `Result` holding the converted `SchemeRepresentation` instance and
            the resolved overarching directive.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If phonotactic constraints are violated.
            RoundtripError: If required roundtrip validation fails.
        """
        relation_partition = self._resolve_intermediate_input(
            string,
            phonology=self.phonology,
            scheme=(scheme := self.get_scheme(scheme_id)),
        )

        return Result(
            scheme.cls(*relation_partition.reduced_scheme_pattern_tuple),
            relation_partition.overarching_directive,
        )

    def convert_to_intermediate(self, string: str, *, scheme_id: str) -> Result:
        """Convert a scheme string into a core phonology representation.

        Args:
            string: Input string in the registered scheme's notation.
            scheme_id: Identifier of the registered scheme for `string`.

        Returns:
            `Result` holding the converted `PhonologyRepresentation` instance
            and the resolved overarching directive.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If phonotactic constraints are violated.
            RoundtripError: If required roundtrip validation fails.
        """
        relation_partition = self._resolve_scheme_input(
            string,
            phonology=(phonology := self.phonology),
            scheme=self.get_scheme(scheme_id),
        )

        return Result(
            phonology.cls(*relation_partition.reduced_intermediate_pattern_tuple),
            relation_partition.overarching_directive,
        )

    def convert_scheme_to_scheme(
        self,
        string: str,
        *,
        from_scheme_id: str,
        to_scheme_id: str,
    ) -> Result:
        """Convert a scheme string into another scheme representation.

        Args:
            string: Input string in the registered scheme's notation.
            from_scheme_id: Identifier of the source registered scheme for `string`.
            to_scheme_id: Identifier of the target registered scheme.

        Returns:
            `Result` holding the converted `SchemeRepresentation` instance and
            the resolved overarching directive.

        Raises:
            KeyError: If `scheme_id` is not registered.
            NoMatchError: If no complete relation partition is found.
            AmbiguityError: If multiple complete relation partitions match.
            PhonotacticError: If phonotactic constraints are violated.
            RoundtripError: If required roundtrip validation fails.
        """
        intermediate_result = self.convert_to_intermediate(
            string,
            scheme_id=from_scheme_id,
        )
        scheme_result = self.convert_to_scheme(
            str(intermediate_result.representation),
            scheme_id=to_scheme_id,
        )

        return Result(
            representation=scheme_result.representation,
            directive=(
                intermediate_result.directive
                if intermediate_result.directive is not SchemeDirective.BIDIRECTIONAL
                else scheme_result.directive
            ),
        )
