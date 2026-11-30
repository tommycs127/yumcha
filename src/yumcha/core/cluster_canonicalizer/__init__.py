"""Unicode grapheme cluster canonicalizer for combining mark ordering."""

from __future__ import annotations

import unicodedata
from types import MappingProxyType
from typing import TYPE_CHECKING

from .helpers import split_clusters, to_cluster_key

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .models import ClusterKey


class ClusterCanonicalizer:
    """Learn combining mark orderings and canonicalize grapheme clusters.

    Extracts cluster orderings from character sets, records minimum mark
    positional ranks, and reorders combining marks within clusters using exact
    cluster lookups first and fallback mark-rank sorting second.
    """

    def __init__(self) -> None:
        """Initialize an empty `ClusterCanonicalizer` instance."""
        self._cluster_map: dict[ClusterKey, str] = {}
        self._mark_rank: dict[str, int] = {}

        self._cluster_map_view: MappingProxyType[ClusterKey, str] = MappingProxyType(
            self._cluster_map
        )
        self._mark_rank_view: MappingProxyType[str, int] = MappingProxyType(
            self._mark_rank
        )

    @property
    def cluster_map(self) -> MappingProxyType[ClusterKey, str]:
        """Return a read-only view of learned cluster keys to cluster strings."""
        return self._cluster_map_view

    @property
    def mark_rank(self) -> MappingProxyType[str, int]:
        """Return a read-only view of minimum positional ranks per mark."""
        return self._mark_rank_view

    def learn(self, charsets: Iterable[Iterable[str]]) -> None:
        """Normalize character sets to NFD and learn cluster and mark orderings.

        Args:
            charsets: Iterable of character sets containing input strings.

        Raises:
            ValueError: If a cluster key maps to conflicting cluster strings.
        """
        charsets_norm = [
            {unicodedata.normalize("NFD", token) for token in charset}
            for charset in charsets
        ]
        self.learn_from_nfd(charsets_norm)

    def learn_from_nfd(self, charsets_nfd: Iterable[Iterable[str]]) -> None:
        """Learn cluster orderings and mark ranks from NFD-normalized charsets.

        Args:
            charsets_nfd: Iterable of character sets already normalized to NFD.

        Raises:
            ValueError: If a cluster key maps to conflicting cluster strings.
        """
        self._learn_ordering(charsets_nfd)
        self._learn_mark_rank()

    def _learn_ordering(self, charsets_nfd: Iterable[Iterable[str]]) -> None:
        """Register canonical cluster strings from NFD character sets.

        Args:
            charsets_nfd: Iterable of NFD-normalized character sets.

        Raises:
            ValueError: If two different cluster strings share the same
                `ClusterKey`.
        """
        seen_sources: dict[ClusterKey, str] = {}
        _cluster_map = self._cluster_map
        get_cluster = _cluster_map.get

        for charset in charsets_nfd:
            for token in charset:
                for cluster in split_clusters(token):
                    if (key := to_cluster_key(cluster)) is None:
                        continue

                    if (learned_key := get_cluster(key)) is None:
                        _cluster_map[key] = cluster
                        seen_sources[key] = token
                    elif learned_key != cluster:
                        raise ValueError(
                            "conflicting canonical cluster order for "
                            + f"{key}: {learned_key!r} (from {seen_sources[key]!r}) "
                            + f"vs {cluster!r} (from {token!r})"
                        )

    def _learn_mark_rank(self) -> None:
        """Update minimum positional ranks for combining marks in learned clusters.

        Skips clusters whose leading character has non-zero combining class.
        """
        mark_rank = self._mark_rank
        get_mark_rank = mark_rank.get
        combining = unicodedata.combining

        for cluster in self._cluster_map.values():
            if combining(cluster[0]) != 0:
                continue

            for pos, mark in enumerate(cluster[1:]):
                if (old_rank := get_mark_rank(mark)) is None or pos < old_rank:
                    mark_rank[mark] = pos

    def canonicalize(self, string: str) -> str:
        """Normalize `string` to NFD and reorder combining marks canonically.

        Args:
            string: Input string to canonicalize.

        Returns:
            NFD string with combining marks in each cluster reordered according
            to learned rules.
        """
        string_nfd = unicodedata.normalize("NFD", string)
        return self.canonicalize_from_nfd(string_nfd)

    def canonicalize_from_nfd(self, text_nfd: str) -> str:
        """Reorder combining marks across all clusters in an NFD string.

        Args:
            text_nfd: Input string already in NFD form.

        Returns:
            String with each cluster reordered according to learned rules.
        """
        return "".join(
            self._canonicalize_cluster(cluster) for cluster in split_clusters(text_nfd)
        )

    def _canonicalize_cluster(self, cluster: str) -> str:
        """Canonicalize a single grapheme cluster string.

        Uses a direct `ClusterKey` lookup when available; otherwise sorts
        combining marks by learned rank (falling back to `float("inf")`) and code
        point order.

        Args:
            cluster: Single grapheme cluster substring.

        Returns:
            Canonicalized cluster string.
        """
        if (key := to_cluster_key(cluster)) is None:
            return cluster

        if (canonical_cluster := self._cluster_map.get(key)) is not None:
            return canonical_cluster

        base = cluster[0]
        marks = list(cluster[1:])
        get_mark_rank = self._mark_rank.get

        marks.sort(key=lambda mark: (get_mark_rank(mark, float("inf")), mark))

        return base + "".join(marks)
