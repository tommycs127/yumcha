from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from ...domain.primitives.result import Result


class ConvertFn(Protocol):
    def __call__(self, string: str, *, scheme_id: str) -> Result: ...
