"""Structured data cell holding canonical and alternative NFD string representations."""

import unicodedata
from dataclasses import dataclass, field

from ....domain.primitives.directives import SchemeDirective

BIDIRECTIONAL = SchemeDirective.BIDIRECTIONAL
FORWARD = SchemeDirective.FORWARD
REVERSE = SchemeDirective.REVERSE


@dataclass(slots=True)
class DataCell:
    """Mutable cell storing a primary NFD string, directive, and reverse alternatives.

    Attributes:
        string: Primary NFD-normalized string value, or `None` before assignment.
        directive: `SchemeDirective` governing `string`, or `None` when unset.
        _alternative_strings: Internal set of NFD-normalized reverse-only
            alternative strings.
    """

    string: str | None = field(init=False, default=None)
    directive: SchemeDirective | None = field(init=False, default=None)
    _alternative_strings: set[str] = field(init=False, default_factory=set)

    def __str__(self) -> str:
        """Format the cell as NFC text with optional forward prefix and alternatives.

        Returns:
            Human-readable string representation with `* ` prefix for `FORWARD`
            cells and sorted alternative strings in parentheses when present.
        """
        string = self.string or ""
        string_nfc = unicodedata.normalize("NFC", string)
        prefix = "* " if self.directive is FORWARD else ""

        if alts := self._alternative_strings:
            return f"{prefix}{string_nfc} ({', '.join(sorted(alts))})".strip()

        return f"{prefix}{string_nfc}"

    @property
    def alternative_strings(self) -> set[str]:
        """Return a shallow copy of the alternative NFD strings set."""
        return self._alternative_strings.copy()

    def add_string(self, string: str, directive: SchemeDirective) -> None:
        """Add or update a string representation under `directive`.

        Normalizes `string` to NFD. Records `REVERSE` strings that differ from
        `self.string` in `_alternative_strings`, sets `self.string` and
        `self.directive` for non-`REVERSE` strings, and raises `ValueError` if
        an identical string arrives with a conflicting directive.

        Args:
            string: Input string to normalize and record.
            directive: Directional rule (`BIDIRECTIONAL`, `FORWARD`, or
                `REVERSE`) associated with `string`.

        Raises:
            ValueError: If `string` matches `self.string` in NFD form with a
                different `directive`.
        """
        string_nfd = unicodedata.normalize("NFD", string)

        if string_nfd != self.string:
            if directive is REVERSE:
                self._alternative_strings.add(string_nfd)
            else:
                self.string = string_nfd
                self.directive = directive
        elif self.string == string_nfd and directive != self.directive:
            raise ValueError(
                f"string {string!r} has collided "
                + f"with local string {self.string!r}"
            )

    def remove_string(self, string: str) -> None:
        """Remove an NFD-normalized string from primary or alternative storage.

        Clears `self.string` when it matches `string` in NFD form—updating
        `self.directive` to `REVERSE` if alternatives remain, or `None`
        otherwise—or discards `string` from `_alternative_strings`.

        Args:
            string: String to normalize to NFD and remove.
        """
        string_nfd = unicodedata.normalize("NFD", string)

        if self.string == string_nfd:
            self.string = ""
            self.directive = REVERSE if self._alternative_strings else None
        else:
            self._alternative_strings.discard(string_nfd)
