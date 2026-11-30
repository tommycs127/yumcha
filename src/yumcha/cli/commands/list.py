"""CLI `list` subcommand for displaying language phonology and scheme metadata."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

from ..common import load_cli_language

if TYPE_CHECKING:
    from typing import Protocol

    from ..common import _CommonArgs

    class _ListArgs(_CommonArgs, Protocol):
        """Protocol for parsed arguments passed to the `list` command."""


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `list` subcommand on `subparsers`.

    Args:
        subparsers: Subparser action container from the top-level CLI parser.
    """
    parser = subparsers.add_parser(
        "list",
        help="list available schemes for a language",
        description="List available schemes for a language.",
    )

    parser.set_defaults(handler=run)


def run(args: _ListArgs) -> int:
    """Execute the `list` subcommand and print phonology and scheme details.

    Args:
        args: Parsed arguments matching `_ListArgs`.

    Returns:
        Exit status `0` on success, or `1` if loading the language fails.
    """
    if (language := load_cli_language(args)) is None:
        return 1

    phonology = language.phonology
    schemes = language.schemes
    max_id_length = max((len(scheme_id) for scheme_id in schemes), default=0)

    print(f"Language ID: {phonology.id}  [{', '.join(phonology.fields)}]")
    print(f"Available schemes ({len(schemes)}):")

    for scheme_id, scheme in sorted(schemes.items()):
        print(f"  - {scheme_id:<{max_id_length}}  [{', '.join(scheme.fields)}]")

    return 0
