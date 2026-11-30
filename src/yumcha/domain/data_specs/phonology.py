"""Data specification containers for phonological definitions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from ..primitives.pattern import Pattern


@dataclass(frozen=True)
class PhonologyData:
    """Validated container holding parsed phonology specification data.

    Attributes:
        id: Identifier of the phonology system.
        fields: Sequence of slot field names defining the feature structure.
        required_domains: Per-slot sets of obligatory values (`*` rows).
        optional_domains: Per-slot sets of optional values (`?` rows).
        negative_pattern_tuples: Sequence of forbidden pattern tuples (`x` rows).
    """

    id: str
    fields: Sequence[str]
    required_domains: Sequence[AbstractSet[str]]
    optional_domains: Sequence[AbstractSet[str]]
    negative_pattern_tuples: Sequence[Sequence[Pattern]]

    def __post_init__(self) -> None:
        """Validate that slot domain and negative constraint lengths match `fields`.

        Raises:
            ValueError: If `required_domains`, `optional_domains`, or any tuple
                in `negative_pattern_tuples` has a length different from
                `len(self.fields)`.
        """
        fields_length = len(self.fields)

        if (required_domains_length := len(self.required_domains)) != fields_length:
            raise ValueError(
                f"expected the length of required domains to be {fields_length}, "
                + f"got {required_domains_length}"
            )

        if (optional_domains_length := len(self.optional_domains)) != fields_length:
            raise ValueError(
                f"expected the length of optional domains to be {fields_length}, "
                + f"got {optional_domains_length}"
            )

        for negative_constraint in self.negative_pattern_tuples:
            if (
                negative_constraint_length := len(negative_constraint)
            ) != fields_length:
                raise ValueError(
                    f"expected the length of negative constraint {negative_constraint!r} "
                    + f"to be {fields_length}, "
                    + f"got {negative_constraint_length}"
                )
