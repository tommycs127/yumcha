"""Shared helper utilities for the Yumcha command-line interface."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from ..loaders.exceptions import LoaderError
from ..loaders.tsv import load_language

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Protocol

    from ..domain.primitives.representation import PhonologyRepresentation
    from ..exceptions import CoreError
    from ..language import Language

    class _CommonArgs(Protocol):
        """Protocol for common parsed arguments."""

        language_id: str
        directory: str | None
        phonology_file_name: str
        phonology_encoding: str
        phonology_newline: str
        schemes_folder_name: str
        schemes_encoding: str
        schemes_newline: str


def load_cli_language(
    args: _CommonArgs,
    *,
    schemes_to_load: Sequence[str] | None = None,
) -> Language[PhonologyRepresentation] | None:
    """Load a language definition and report loading errors to `sys.stderr`.

    Args:
        args: Common parsed arguments.
        schemes_to_load: Optional sequence of scheme IDs.

    Returns:
        Loaded `Language` instance on success, or `None` if a `LoaderError`,
        `OSError`, or `ValueError` occurs.
    """
    try:
        return load_language(
            args.language_id,
            directory=args.directory,
            schemes_to_load=schemes_to_load,
            phonology_file_name=args.phonology_file_name,
            phonology_encoding=args.phonology_encoding,
            phonology_newline=args.phonology_newline,
            schemes_folder_name=args.schemes_folder_name,
            schemes_encoding=args.schemes_encoding,
            schemes_newline=args.schemes_newline,
        )
    except (LoaderError, OSError, ValueError) as err:
        print(f"Error loading language {args.language_id!r}: {err}", file=sys.stderr)
        return None


def get_input_tokens(
    *,
    args_text: Sequence[str],
    action_name: str,
    separator: str = " ",
) -> list[str] | None:
    """Resolve input tokens from CLI arguments or standard input.

    Joins non-empty `args_text` items with spaces, or reads from `sys.stdin`
    when it is not a TTY, then strips surrounding whitespace and splits on
    `separator` while filtering out empty tokens.

    Args:
        args_text: Positional text arguments supplied on the command line.
        action_name: Verb phrase describing the subcommand (e.g., `"convert"`)
            used in the missing-input error message.
        separator: Non-empty literal delimiter used to split the input text.
            Defaults to `" "`.

    Returns:
        List of non-empty input tokens, or `None` if `separator` is empty or no
        input source is available.
    """
    if not separator:
        print("Input separator must not be empty", file=sys.stderr)
        return None

    if args_text:
        text = " ".join(args_text)
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        print(f"No input text provided to {action_name}", file=sys.stderr)
        return None

    return [token for token in text.strip().split(separator) if token]


def report_core_error(action: str, token: str, err: CoreError) -> None:
    """Write a standardized `CoreError` message to `sys.stderr`.

    Args:
        action: Action participle being performed when the error occurred
            (e.g., `"converting"`, `"parsing"`, or `"tokenizing"`).
        token: Input token that triggered `err`.
        err: Caught `CoreError` instance to display.
    """
    print(f"Error {action} token {token!r}: {err}", file=sys.stderr)
