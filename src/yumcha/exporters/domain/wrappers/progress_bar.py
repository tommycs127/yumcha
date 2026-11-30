"""Progress bar protocols and wrapper helper for tqdm-style iterables."""

from collections.abc import Callable, Iterable, Iterator, Sized
from typing import Protocol


class ProgressBarInstance[T](Iterator[T], Protocol):
    """Protocol for an active `tqdm`-style progress bar iterator.

    Combines `Iterator[T]` with description updates so wrapped iterators can
    report progress and dynamic status text per item.
    """

    def set_description(
        self,
        desc: str | None = None,
        refresh: bool = True,
    ) -> None:
        """Set or clear the description text shown next to the progress bar.

        Args:
            desc: Description text to display, or `None` to clear it.
            refresh: Whether to refresh the progress bar display immediately.
        """
        ...


class ProgressBarWrapper(Protocol):
    """Protocol for `tqdm`-style progress bar factory callables."""

    def __call__[T](
        self,
        iterable: Iterable[T],
        *args,
        **kwargs,
    ) -> ProgressBarInstance[T]:
        """Wrap `iterable` in an active `tqdm`-style progress bar instance.

        Args:
            iterable: Source iterable to track during iteration.
            *args: Extra positional arguments forwarded to the progress bar
                factory.
            **kwargs: Extra keyword arguments (such as `total`, `desc`, or
                `leave`) forwarded to the progress bar factory.

        Returns:
            Active `ProgressBarInstance[T]` yielding items from `iterable`.
        """
        ...


def wrap_progress[T](
    *,
    iterable: Iterable[T],
    wrapper: ProgressBarWrapper | None = None,
    total: int | None = None,
    desc: str | Callable[[T], str] | None = None,
    **kwargs,
) -> Iterable[T]:
    """Wrap `iterable` with an optional `tqdm`-style progress bar and description.

    Returns `iterable` unchanged when `wrapper` is `None`. Otherwise constructs
    the progress bar with `total` (inferred from `len(iterable)` when `total` is
    `None` and `iterable` is `Sized`) and yields each item while updating the
    description if `desc` is given.

    Args:
        iterable: Source iterable of items of type `T`.
        wrapper: Optional `tqdm`-style progress bar factory. When `None`,
            `iterable` is returned directly without wrapping.
        total: Optional expected item count passed to `wrapper`. Inferred from
            `len(iterable)` when `None` and `iterable` implements `Sized`.
        desc: Optional static description string or callable taking an item of
            type `T` and returning a description string per step.
        **kwargs: Additional keyword arguments forwarded to `wrapper`.

    Returns:
        Iterable yielding items of type `T` from the wrapped progress bar.
    """
    if wrapper is None:
        return iterable

    if total is not None:
        progress_bar = wrapper(iterable, total=total, **kwargs)
    elif isinstance(iterable, Sized):
        progress_bar = wrapper(iterable, total=len(iterable), **kwargs)
    else:
        progress_bar = wrapper(iterable, **kwargs)

    set_description = progress_bar.set_description

    def _generator() -> Iterator[T]:
        """Yield items from `progress_bar` while applying `desc` updates.

        Yields:
            Items of type `T` from `progress_bar`.
        """
        if desc is None:
            for item in progress_bar:
                yield item
        elif isinstance(desc, str):
            for item in progress_bar:
                set_description(desc)
                yield item
        else:
            for item in progress_bar:
                set_description(desc(item))
                yield item

    return _generator()
