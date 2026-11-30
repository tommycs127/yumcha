"""Immutable pairing of a relation index with its `Relation` instance."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .relation import Relation


@dataclass(frozen=True)
class IndexedRelation:
    """Relation paired with its positional index in a relation collection.

    Attributes:
        idx: Zero-based index of the relation within its source collection.
        relation: The indexed `Relation` instance.
    """

    idx: int
    relation: Relation
