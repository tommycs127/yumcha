"""Top-level argument parser construction and dispatch for the Yumcha CLI."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

from .commands import convert, export, list, parse, tokenize

if TYPE_CHECKING:
    from collections.abc import Sequence


def build_parser() -> argparse.ArgumentParser:
    """Create and configure the top-level CLI parser and subcommands.

    Registers the shared `language` and `-d` / `--dir` options, creates the
    required `command` subparser group, and attaches the `list`, `convert`,
    `parse`, and `tokenize` subcommands.

    Returns:
        Configured `argparse.ArgumentParser` instance for the CLI.
    """
    parser = argparse.ArgumentParser(
        prog="yumcha",
        description="A declarative, phonology-oriented transliteration engine.",
    )

    parser.add_argument(
        "-l",
        "--language",
        dest="language_id",
        required=True,
        help="language identifier",
    )
    parser.add_argument(
        "-d",
        "--dir",
        dest="directory",
        type=Path,
        default=None,
        help=(
            "custom root directory containing language data packages "
            + "(omit to use built-in data)"
        ),
    )
    parser.add_argument(
        "--phonology-file-name",
        dest="phonology_file_name",
        default="phonology.tsv",
        help="filename of the phonology TSV file inside the language directory",
    )
    parser.add_argument(
        "--phonology-encoding",
        dest="phonology_encoding",
        default="utf-8",
        help="character encoding used when opening the phonology resource",
    )
    parser.add_argument(
        "--phonology-newline",
        dest="phonology_newline",
        default="",
        help="newline mode passed when opening the phonology resource",
    )
    parser.add_argument(
        "--schemes-folder-name",
        dest="schemes_folder_name",
        default="schemes",
        help="subdirectory name containing scheme TSV files",
    )
    parser.add_argument(
        "--schemes-encoding",
        dest="schemes_encoding",
        default="utf-8",
        help="character encoding used when opening the scheme resources",
    )
    parser.add_argument(
        "--schemes-newline",
        dest="schemes_newline",
        default="",
        help="newline mode passed when opening the scheme resources",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    list.register(subparsers)
    convert.register(subparsers)
    parse.register(subparsers)
    tokenize.register(subparsers)
    export.register(subparsers)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI arguments, invoke `args.handler(args)`, and return exit status.

    Args:
        argv: Optional argument sequence excluding the program name. Defaults to
            `None` so `argparse` reads `sys.argv[1:]`.

    Returns:
        Exit status integer returned by the selected command handler.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    return args.handler(args)
