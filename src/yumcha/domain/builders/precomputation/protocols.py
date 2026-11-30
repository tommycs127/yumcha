"""Callable protocol definitions for implicit negative sequence precomputation."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from typing import Protocol

    from ....domain.primitives.indexed_relation import IndexedRelation
    from ....domain.primitives.pattern import Pattern
    from ....domain.primitives.pattern_tuple import PatternTuple
    from ....domain.primitives.relation import Relation
    from ....domain.primitives.relation_partition import RelationPartition

    class GetPatternTupleFn(Protocol):
        """Extract a `PatternTuple` from a relation."""

        def __call__(self, relation: Relation) -> PatternTuple: ...

    class GetReducedPatternTupleFn(Protocol):
        """Extract a reduced `PatternTuple` from a constructed relation partition."""

        def __call__(self, partition: RelationPartition) -> PatternTuple: ...

    class QueryMaskFn(Protocol):
        """Compute a bitmask of matching entries for a pattern sequence."""

        def __call__(
            self,
            pattern_tuple: Sequence[Pattern],
            *,
            ignore_ellipsis: bool = ...,
        ) -> int: ...

    class ExtractByMaskFn(Protocol):
        """Yield indexed relations matching a relation bitmask."""

        def __call__(self, mask: int) -> Iterable[IndexedRelation]: ...
