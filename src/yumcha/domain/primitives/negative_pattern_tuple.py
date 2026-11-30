"""Pattern tuple representing disallowed sequences with optional replacement suggestions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .pattern_tuple import PatternTuple

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .pattern import Pattern


class NegativePatternTuple(PatternTuple):
    """Disallowed pattern tuple with an optional replacement suggestion tuple.

    When a non-`None` `suggestion` is provided, it must match both the length
    and slot mask of this tuple so innocent slots from a candidate tuple can be
    merged into the suggested pattern.
    """

    def __init__(
        self,
        iterable: Iterable[Pattern],
        suggestion: PatternTuple | None = None,
    ) -> None:
        """Initialize a negative pattern tuple and validate any suggestion.

        Args:
            *args: Positional arguments forwarded to `PatternTuple.__init__`.
            suggestion: Optional replacement `PatternTuple` sharing the same
                length and slot mask as this tuple.
            **kwargs: Keyword arguments forwarded to `PatternTuple.__init__`.

        Raises:
            ValueError: If `suggestion` is provided and its length or slot mask
                differs from this tuple.
        """
        super().__init__(iterable)

        if suggestion is not None:
            if len(suggestion) != len(self):
                raise ValueError(
                    f"expected suggestion length to be {len(self)}, "
                    + f"got {len(suggestion)}"
                )

            if self.mask != suggestion.mask:
                raise ValueError(
                    f"{suggestion!r} and {self!r} "
                    + "must share the same slot pattern (mask)"
                )

        self._suggestion: PatternTuple | None = suggestion

    @property
    def suggestion(self) -> PatternTuple | None:
        """Replacement `PatternTuple` associated with this negative tuple, if any."""
        return self._suggestion

    def suggest(self, pattern_tuple: PatternTuple) -> PatternTuple | None:
        """Build a suggested pattern tuple by combining `suggestion` with innocent slots.

        Preserves slots from `pattern_tuple` outside `self.mask` ("innocent"
        slots) and merges them with `self.suggestion`.

        Args:
            pattern_tuple: Candidate `PatternTuple` to adapt using `suggestion`.

        Returns:
            A merged `PatternTuple` suggestion, or `None` if no `suggestion` is
            configured.

        Raises:
            ValueError: If `pattern_tuple` has a different length than this tuple.
        """
        if len(pattern_tuple) != len(self):
            raise ValueError(
                f"expected pattern tuple length to be {len(self)}, "
                + f"got {len(pattern_tuple)}"
            )

        if (suggestion := self._suggestion) is None:
            return None

        innocent_slots = pattern_tuple.filter(~self.mask)
        return suggestion.union(innocent_slots)
