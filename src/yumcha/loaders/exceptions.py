"""Custom exception types raised during resource loading, parsing, and I/O errors."""

from __future__ import annotations

from importlib.resources.abc import Traversable


class LoaderError(Exception):
    """Base exception for errors raised while reading or parsing resources.

    Attributes:
        verb: Action verb used when formatting the error message.
        path: File path or `Traversable` resource where the error occurred.
        cause: Underlying exception that triggered this error, if any.
    """

    verb: str = "process"

    def __init__(
        self,
        path: str | Traversable,
        cause: Exception | None = None,
    ) -> None:
        """Initialize a `LoaderError` with the target resource and root cause.

        Args:
            path: File path or `Traversable` resource where the failure occurred.
            cause: Optional underlying exception that caused the error.
        """
        self.path: str | Traversable = path
        self.cause: Exception | None = cause

        filename = path.name if isinstance(path, Traversable) else str(path)
        message = f"failed to {self.verb} file {filename!r}"
        if cause is not None:
            message += f": {cause}"

        super().__init__(message)


class ReadError(LoaderError, OSError):
    """Exception raised when reading a file or resource fails with an I/O error."""

    verb = "read"


class ParseError(LoaderError, ValueError):
    """Exception raised when parsing resource contents fails validation."""

    verb = "parse"
