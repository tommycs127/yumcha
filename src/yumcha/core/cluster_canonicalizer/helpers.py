"""Helper utilities for Unicode grapheme cluster splitting and key conversion."""

import unicodedata

from .models import ClusterKey


def split_clusters(text_nfd: str) -> tuple[str, ...]:
    """Split an NFD-normalized string into grapheme clusters.

    Starts a new cluster whenever a character has combining class `0`
    (`unicodedata.combining(char) == 0`) and appends subsequent non-zero
    combining characters to the active cluster. Leading combining marks at the
    start of `text_nfd` are grouped together until a base character appears.

    Args:
        text_nfd: String normalized in NFD form.

    Returns:
        Tuple of cluster strings extracted from `text_nfd`.
    """
    clusters: list[str] = []
    current = ""
    append = clusters.append

    for char in text_nfd:
        if unicodedata.combining(char) == 0:
            if current:
                append(current)
            current = char
        else:
            if not current:
                current = char
            else:
                current += char

    if current:
        append(current)

    return tuple(clusters)


def to_cluster_key(char: str) -> ClusterKey | None:
    """Convert a cluster string into a canonical `ClusterKey` when valid.

    Extracts `char[0]` as the base character and sorts remaining combining
    characters into a tuple so equivalent mark sets map to the same key.

    Args:
        char: Cluster string starting with a base character followed by zero or
            more combining marks.

    Returns:
        `ClusterKey(base, marks)` with lexicographically sorted combining
        characters, or `None` if `char` is empty or starts with a combining
        mark.
    """
    if char == "":
        return None

    base = char[0]

    if unicodedata.combining(base) != 0:
        return None

    marks = tuple(sorted(char[1:]))
    return ClusterKey(base, marks)
