"""Sequential multi-domain tokenizer using backtracking over ordered vocabularies."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence


class Tokenizer:
    """Backtracking tokenizer matching strings against an ordered domain sequence.

    Learns one or more domain vocabulary sequences and yields every substring
    tuple that concatenates to the input string with each token drawn from its
    corresponding domain.
    """

    __slots__ = (
        "_allows_empty",
        "_domains",
        "_max_lengths",
    )

    def __init__(self) -> None:
        """Initialize a `Tokenizer` with uninitialized domain vocabularies."""
        self._domains: tuple[frozenset[str], ...] | None = None
        self._max_lengths: tuple[int, ...] | None = None
        self._allows_empty: tuple[bool, ...] | None = None

    def learn_domains(self, domains: Sequence[frozenset[str]]) -> None:
        """Set or merge ordered domain vocabularies and precompute search bounds.

        On the first call, stores `domains` as a tuple. On subsequent calls,
        unions each domain with the existing domain at the same slot index and
        refreshes maximum token lengths and empty-string allowances.

        Args:
            domains: Non-empty sequence of `frozenset` vocabularies, one per
                token slot.

        Raises:
            ValueError: If `domains` is empty on initial setup, or if its
                length differs from the already-learned domain sequence.
        """
        if self._domains is None:
            if not domains:
                raise ValueError("empty sequence of domains")
            self._domains = tuple(domains)
        else:
            domains_length = len(domains)
            existing_domains_length = len(self._domains)

            if domains_length != existing_domains_length:
                raise ValueError(
                    f"expected length of domains to be {existing_domains_length}, "
                    f"got {domains_length}"
                )

            self._domains = tuple(
                required | optional
                for required, optional in zip(self._domains, domains)
            )

        # Precompute maximum string length per domain to optimize search bounds
        self._max_lengths = tuple(
            max((len(string) for string in domain), default=0)
            for domain in self._domains
        )

        # Precompute which domains allow empty string matches
        self._allows_empty = tuple("" in domain for domain in self._domains)

    def tokenize(self, string: str) -> Iterator[tuple[str, ...]]:
        """Yield all valid token tuples matching `string` across learned domains.

        Searches longest-to-shortest prefixes per domain slot and yields each
        complete tuple that consumes the full input `string`.

        Args:
            string: Input string to segment into domain tokens.

        Yields:
            Tuple of matched token strings, one per slot in `self._domains`.

        Raises:
            RuntimeError: If `learn_domains` has not been called first.
        """
        domains = self._domains
        max_lengths = self._max_lengths
        allows_empty = self._allows_empty

        if domains is None or max_lengths is None or allows_empty is None:
            raise RuntimeError(
                "no domains given; call learn_domains() before tokenize()"
            )

        domains_length = len(domains)

        def _backtrack(
            remaining_string: str,
            idx: int,
            current_pattern_tuple: list[str],
        ) -> Iterator[tuple[str, ...]]:
            """Recursively match remaining prefixes from slot `idx` onward.

            Args:
                remaining_string: Unmatched suffix of the input string.
                idx: Current slot index in `domains`.
                current_pattern_tuple: Mutable stack of tokens matched so far.

            Yields:
                Complete token tuples when all slots match and no suffix remains.
            """
            if idx == domains_length:
                if not remaining_string:
                    yield tuple(current_pattern_tuple)
                return

            domain = domains[idx]
            max_length = min(len(remaining_string), max_lengths[idx])
            min_length = 0 if allows_empty[idx] else 1

            append_current_pattern = current_pattern_tuple.append
            pop_current_pattern = current_pattern_tuple.pop

            for length in range(max_length, min_length - 1, -1):
                if (prefix := remaining_string[:length]) in domain:
                    append_current_pattern(prefix)

                    yield from _backtrack(
                        remaining_string[length:],
                        idx + 1,
                        current_pattern_tuple,
                    )

                    pop_current_pattern()

        yield from _backtrack(string, 0, [])
