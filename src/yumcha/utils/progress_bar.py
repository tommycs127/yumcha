"""Lightweight, zero-dependency terminal progress bar for Python iterables.

This module provides `ProgressBar`, a `tqdm`-compatible iterator and context
manager that renders a real-time terminal progress bar with elapsed time, ETA,
and iteration rate using only the Python standard library.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Iterator, Sized
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from collections.abc import Iterable
    from types import TracebackType
    from typing import Self, TextIO

__all__ = ["ProgressBar"]


def _format_duration(seconds: float) -> str:
    """Format a duration in seconds into MM:SS or HH:MM:SS.

    Args:
        seconds: Elapsed or remaining time in seconds.

    Returns:
        A formatted string in `MM:SS` format if under an hour, or
        `HH:MM:SS` if an hour or longer.
    """
    hours, remainder = divmod(int(seconds), 3600)
    mins, secs = divmod(remainder, 60)

    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


class ProgressBar[T](Iterator[T]):
    """Zero-dependency `tqdm`-compatible progress bar with nested sub-bar support."""

    _active_bars: ClassVar[list[ProgressBar[object]]] = []

    def __init__(
        self,
        iterable: Iterable[T],
        desc: str | None = "Progress",
        total: int | None = None,
        leave: bool = True,
        mininterval: float = 0.25,
        ascii: bool | str = " ▏▎▍▌▋▊▉█",
        disable: bool = False,
        unit: str = "it",
        bar_length: int = 20,
        sym_head: str = "|",
        sym_tail: str = "|",
        file: TextIO | None = None,
        position: int | None = None,
    ) -> None:
        """Initialize the progress bar wrapper around `iterable`.

        Args:
            iterable: The collection or stream of items to iterate over.
            desc: Label prefix displayed before the progress bar. Pass `None`
                or `""` to omit the prefix.
            total: Expected number of items. Inferred via `len()` if `None`
                and `iterable` implements `Sized`.
            leave: Whether to keep the progress bar visible on screen after
                completion. Defaults to `True` for the top-level bar and
                automatically clears sub-bars if `leave=False` is passed.
            mininterval: Minimum time in seconds between terminal redraws.
            ascii: If `True`, uses `" 123456789#"` for the bar. If a string of
                at least 2 characters is passed, index `0` is used as padding,
                the last character as full fill, and intermediate characters as
                fractional sub-blocks.
            disable: If `True`, completely disables progress output and yields
                items with zero overhead.
            unit: String label for each iteration unit (e.g., `"it"`, `"rows"`).
            bar_length: Character width of the progress bar interior.
            sym_head: Character(s) rendered at the start of the bar.
            sym_tail: Character(s) rendered at the end of the bar.
            file: Output stream to write to. Defaults to `sys.stdout`.
            position: Explicit vertical row offset (`0` = top bar, `1` = first
                sub-bar, etc.). Automatically assigned if `None`.

        Raises:
            ValueError: If `ascii` is a string shorter than 2 characters.
        """
        self._iterator: Iterator[T] = iter(iterable)
        self.desc: str = desc or ""
        self.leave: bool = leave
        self.mininterval: float = mininterval
        self.disable: bool = disable
        self.unit: str = unit
        self.bar_length: int = bar_length
        self.sym_head: str = sym_head
        self.sym_tail: str = sym_tail
        self.file: TextIO = file if file is not None else sys.stdout
        self._explicit_position: int | None = position
        self.position: int = 0

        charset: str = " 123456789#" if ascii is True else (ascii or "░█")
        if len(charset) < 2:
            raise ValueError("ascii string must contain at least 2 characters.")

        self._pad_char: str = charset[0]
        self._fill_char: str = charset[-1]
        self._sub_chars: str = charset[1:-1]

        if total is None and isinstance(iterable, Sized):
            total = len(iterable)
        self.total: int | None = total

        self.count: int = 0
        self._start_time: float = time.perf_counter()
        self._last_print: float = self._start_time
        self._started: bool = False
        self._closed: bool = False

    def _register(self) -> None:
        """Assign a vertical row slot and reserve space in the terminal."""
        if self._explicit_position is not None:
            self.position = self._explicit_position
        else:
            used_positions = {bar.position for bar in self._active_bars}
            pos = 0
            while pos in used_positions:
                pos += 1
            self.position = pos

        self._active_bars.append(self)  # type: ignore[arg-type]

        # Ensure a blank line exists below the anchor row for nested bars
        if self.position > 0:
            self.file.write("\n" * self.position + f"\033[{self.position}A")
            self.file.flush()

    def set_description(
        self,
        desc: str | None = None,
        refresh: bool = True,
    ) -> None:
        """Set or clear the description text shown next to the progress bar.

        Args:
            desc: Description text to display, or `None` to clear it.
            refresh: Whether to redraw the progress bar immediately if
                `mininterval` has elapsed since the last update.
        """
        new_desc = desc or ""
        if new_desc == self.desc:
            return
        self.desc = new_desc
        if refresh and self._started and not self.disable:
            now = time.perf_counter()
            if now - self._last_print >= self.mininterval:
                self._render()
                self._last_print = now

    def _build_bar(self, fraction: float) -> str:
        """Build the interior progress bar string with sub-character precision."""
        exact_fill = min(float(self.bar_length), max(0.0, fraction * self.bar_length))
        full_blocks = int(exact_fill)
        remainder = exact_fill - full_blocks

        if full_blocks < self.bar_length and self._sub_chars and remainder > 0:
            mid_char = self._sub_chars[int(remainder * len(self._sub_chars))]
            empty_blocks = self.bar_length - full_blocks - 1
        else:
            mid_char = ""
            empty_blocks = self.bar_length - full_blocks

        return (
            f"{self._fill_char * full_blocks}{mid_char}{self._pad_char * empty_blocks}"
        )

    def _format_line(self) -> str:
        """Format the complete single-line progress status text."""
        elapsed = time.perf_counter() - self._start_time
        elapsed_str = _format_duration(elapsed)
        rate = self.count / elapsed if self.count > 0 and elapsed > 0 else 0.0
        rate_str = f"{rate:.1f} {self.unit}/s"
        prefix = f"{self.desc}: " if self.desc else ""

        if self.total is not None:
            fraction = self.count / self.total if self.total > 0 else 1.0
            bar_body = self._build_bar(fraction)

            if self.count > 0 and elapsed > 0:
                eta = (elapsed / self.count) * max(0, self.total - self.count)
                eta_str = _format_duration(eta)
            else:
                eta_str = "--:--"

            return (
                f"{prefix}{self.sym_head}{bar_body}{self.sym_tail} "
                + f"{self.count}/{self.total} ({fraction:.0%}) "
                + f"[{elapsed_str}<{eta_str}, {rate_str}]"
            )

        return f"{prefix}{self.count} {self.unit} [{elapsed_str}, {rate_str}]"

    def _write_at_position(self, text: str) -> None:
        """Move cursor to `self.position`, write `text`, and return cursor to row 0."""
        if self.position > 0:
            # Move down `position` lines, write from column 0, move back up
            self.file.write(
                f"\033[{self.position}B\r{text}\033[K\033[{self.position}A\r"
            )
        else:
            self.file.write(f"\r{text}\033[K")
        self.file.flush()

    def _render(self) -> None:
        """Write and immediately flush the current progress line."""
        if self.disable:
            return
        self._write_at_position(self._format_line())

    def close(self) -> None:
        """Finalize and clean up the progress bar line."""
        if self._closed or self.disable:
            return
        self._closed = True

        if self in self._active_bars:
            self._active_bars.remove(self)  # type: ignore[arg-type]

        if not self.leave:
            # Erase this bar's row and return cursor to row 0
            self._write_at_position("")
        elif self.position == 0:
            # Top-level bar finished: move cursor below all lines cleanly
            self.file.write("\n")
            self.file.flush()

    def __iter__(self) -> Self:
        """Return the progress bar iterator instance itself."""
        return self

    def __next__(self) -> T:
        """Advance the underlying iterator by one item and update progress."""
        if self.disable:
            return next(self._iterator)

        if not self._started:
            self._started = True
            self._register()
            self._start_time = time.perf_counter()
            self._last_print = self._start_time
            self._render()

        try:
            item = next(self._iterator)
        except StopIteration:
            if self.total is None or self.count != self.total:
                self._render()
            self.close()
            raise
        except BaseException:
            self.close()
            raise

        self.count += 1
        if (now := time.perf_counter()) - self._last_print >= self.mininterval or (
            self.total is not None and self.count >= self.total
        ):
            self._render()
            self._last_print = now

        return item

    def __enter__(self) -> Self:
        """Enter the runtime context for the progress bar."""
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        """Exit the runtime context and finalize the progress bar display."""
        self.close()
