"""Directives controlling how phonological pattern tuples are validated."""

from enum import Enum


class PhonologyDirective(Enum):
    """Directives specifying validation rules for phonological pattern tuples.

    Attributes:
        REQUIRED: Pattern tuple must be satisfied (`*`).
        OPTIONAL: Pattern tuple is optional (`?`).
        INVALID: Pattern tuple is disallowed (`x`).
    """

    REQUIRED = "*"
    OPTIONAL = "?"
    INVALID = "x"
