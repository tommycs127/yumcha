"""Pattern type definitions.

Defines core type aliases for pattern elements, representing either concrete
string elements or wildcard placeholders.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import EllipsisType

type Pattern = str | EllipsisType
"""Type alias representing either a character pattern string or a wildcard (`...`)."""
