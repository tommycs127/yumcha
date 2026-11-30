"""Base metaclass and mixin for directional scheme directive enums."""

from abc import ABCMeta
from enum import Enum, EnumMeta
from typing import ClassVar


class AbstractDirectiveMeta(EnumMeta, ABCMeta):
    """Metaclass combining `EnumMeta` and `ABCMeta` for directive enums.

    Enforces that concrete enum subclasses define all members listed in
    `_REQUIRED_MEMBERS` (`BIDIRECTIONAL`, `FORWARD`, and `REVERSE`).
    """

    _REQUIRED_MEMBERS: ClassVar[frozenset[str]] = frozenset(
        {"BIDIRECTIONAL", "FORWARD", "REVERSE"}
    )

    def __init__(
        cls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, object],
        **kwargs: object,
    ) -> None:
        """Initialize the enum class and verify required directional members.

        Skips member validation for `DirectionalDirectiveMixin` itself, then
        checks that every member in `_REQUIRED_MEMBERS` is present on `cls`.

        Args:
            name: Name of the enum class being created.
            bases: Base classes of the enum class.
            namespace: Class namespace mapping defined members and attributes.
            **kwargs: Additional keyword arguments forwarded to `EnumMeta.__init__`.

        Raises:
            ValueError: If `cls` is not `DirectionalDirectiveMixin` and lacks
                any member in `_REQUIRED_MEMBERS`.
        """
        super().__init__(name, bases, namespace, **kwargs)

        if name == "DirectionalDirectiveMixin":
            return

        if missing := (cls._REQUIRED_MEMBERS - cls.__members__.keys()):
            missing_fmt = ", ".join(sorted(missing))
            raise ValueError(
                f"failed to instantiate class {cls.__name__}: "
                f"missing required enum member(s): {missing_fmt}"
            )


class DirectionalDirectiveMixin(Enum, metaclass=AbstractDirectiveMeta):
    """Base mixin defining directional logic for Enum subclasses.

    Subclasses using `AbstractDirectiveMeta` must define `BIDIRECTIONAL`,
    `FORWARD`, and `REVERSE` enum members unless they extend an enum that
    already provides them.
    """
