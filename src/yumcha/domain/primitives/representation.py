"""Data representations for phonological features and schemes.

Provides abstract and base dataclass containers for feature structures,
enabling normalized string generation and iteration over field slots.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, ClassVar, Protocol, TypeVar, override

if TYPE_CHECKING:
    from collections.abc import Iterator


@dataclass(frozen=True, slots=True)
class Representation(Iterable[str]):
    """An abstract immutable container representing feature structures.

    Subclasses define fields corresponding to individual features or phonological slots.
    Iterating over a `Representation` yields the value of each field in definition order.
    """

    _SLOT_NAMES: ClassVar[tuple[str, ...]] = ()
    """Class-level attribute populated automatically per concrete subclass"""

    @override
    def __str__(self) -> str:
        """Returns the NFC-normalized string composed by joining all field values.

        Returns:
            A single Unicode string representing the complete phone or sequence.
        """
        return self.nfc

    @override
    def __iter__(self) -> Iterator[str]:
        """Iterates through field values in definition order.

        Yields:
            str: The string representation of each feature field value.
        """
        for f in fields(self):
            yield getattr(self, f.name)

    def __getattr__(self, name: str) -> str:
        """Handles lookup attempts for non-existent attributes.

        Args:
            name: The name of the attribute being accessed.

        Raises:
            AttributeError: Always raised with a formatted message indicating the missing attribute.
        """
        raise AttributeError(
            f"'{self.__class__.__name__}' object has no attribute {name!r}"
        )

    @property
    def nfc(self) -> str:
        """Returns the NFC-normalized string composed by joining all field values.

        Returns:
            A single Unicode string representing the complete phone or sequence.
        """
        return unicodedata.normalize("NFC", "".join(map(str, self)))

    @property
    def nfd(self) -> str:
        """Returns the NFD-normalized string composed by joining all field values.

        Returns:
            A single Unicode string representing the complete phone or sequence.
        """
        return unicodedata.normalize("NFD", "".join(map(str, self)))


@dataclass(frozen=True, slots=True)
class PhonologyRepresentation(Representation):
    """Base class for intermediate phonological feature dataclasses."""


@dataclass(frozen=True, slots=True)
class SchemeRepresentation(Representation):
    """Base class for scheme-specific feature dataclasses."""


Representation_co = TypeVar("Representation_co", bound=Representation, covariant=True)
"""Covariant TypeVar constrained to `Representation` subtypes."""


class RepresentationConstructor(Protocol[Representation_co]):
    """Protocol for dynamically instantiated `Representation` constructors.

    Provides a flexible instantiation interface accepting variable positional
    `*args` and keyword `**kwargs` string arguments to satisfy static type checkers
    when invoking dynamically generated dataclass types.
    """

    def __call__(self, *args: str, **kwargs: str) -> Representation_co:
        """Instantiates a `Representation` instance using variable positional or keyword arguments.

        Args:
            *args: Feature values provided in positional order.
            **kwargs: Feature slot values provided by field name.

        Returns:
            An instance of the bound `Representation_co` subtype.
        """
        ...
