"""Core domain exception hierarchy for phonological and scheme resolution."""

from __future__ import annotations


class CoreError(Exception):
    """Base exception for all core phonological and scheme errors."""


class SchemeError(CoreError):
    """Base exception for errors raised during scheme processing."""


class PhonologyError(SchemeError):
    """Exception raised when a scheme fails phonemic validation against phonology."""


class PartitionError(CoreError):
    """Base exception for errors encountered while building a relation partition."""


class EmptyPartitionError(PartitionError):
    """Exception raised when constructing a relation partition from empty input."""


class ContradictoryPartitionError(PartitionError):
    """Exception raised when a partition contains conflicting directives."""


class UnformablePartitionError(PartitionError):
    """Exception raised when a partition cannot form a valid pattern tuple."""


class ResolutionError(CoreError):
    """Base exception for errors when input resolution produces no valid result."""


class IntendedResolutionError(ResolutionError):
    """Base exception for resolution failures caused by rules or constraints."""


class NoMatchError(IntendedResolutionError):
    """Exception raised when no matching rule or partition can be resolved."""


class PhonotacticError(IntendedResolutionError):
    """Exception raised when a resolved candidate violates phonotactic rules."""


class RoundtripError(IntendedResolutionError):
    """Exception raised when roundtrip conversion does not match the input."""


class UnintendedResolutionError(ResolutionError):
    """Base exception for unexpected resolution failures requiring attention."""


class AmbiguityError(UnintendedResolutionError):
    """Exception raised when input resolves to multiple ambiguous candidates."""
