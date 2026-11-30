"""Data representations for rule application and mapping results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .directives import SchemeDirective
    from .representation import Representation


@dataclass(frozen=True, slots=True)
class Result:
    """Represents the output of a mapping operation pairing a representation with its directive.

    Attributes:
        representation: The representation instance resulting from the mapping.
        directive: The directive associated with the mapping.
    """

    representation: Representation
    directive: SchemeDirective

    @property
    def rep(self) -> Representation:
        """Alias for the representation attribute."""
        return self.representation

    @property
    def dir(self) -> SchemeDirective:
        """Alias for the directive attribute."""
        return self.directive
