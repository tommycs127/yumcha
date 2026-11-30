"""CLI `parse` subcommand for parsing text into slot-by-slot representations."""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING

from ...exceptions import CoreError
from ...utils.format import tabulate
from ..common import get_input_tokens, load_cli_language

if TYPE_CHECKING:
    from typing import Protocol

    from ..common import _CommonArgs

    class _ParseArgs(_CommonArgs, Protocol):
        """Protocol for parsed arguments passed to the `parse` command."""

        scheme_id: str
        intermediate: bool
        input_separator: str
        text: list[str]


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `parse` subcommand and its options on `subparsers`.

    Args:
        subparsers: Subparser action container from the top-level CLI parser.
    """
    parser = subparsers.add_parser(
        "parse",
        help="parse text into slot-by-slot representations",
        description=(
            "Parse input text into slot-by-slot representations. "
            + "With --intermediate, scheme constraints still apply and may reject "
            + "inputs that are valid in the standalone phonology."
        ),
    )
    parser.add_argument(
        "scheme_id",
        help="target scheme ID",
    )
    parser.add_argument(
        "-i",
        "--intermediate",
        dest="intermediate",
        action="store_true",
        help="parse as intermediate representation",
    )
    parser.add_argument(
        "--input-separator",
        default=" ",
        help="literal delimiter between input tokens (default: space)",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="input text (reads from stdin if omitted)",
    )
    parser.set_defaults(handler=run)


def run(args: _ParseArgs) -> int:
    """Execute the `parse` subcommand and print a tab-separated slot table.

    Args:
        args: Parsed arguments matching `_ParseArgs`.

    Returns:
        Exit status `0` on success, or `1` if input or language loading fails,
        `args.scheme` is unknown when `--intermediate` is not set, or parsing
        raises `CoreError`.
    """
    scheme_id = args.scheme_id

    if (language := load_cli_language(args, schemes_to_load=[scheme_id])) is None:
        return 1

    if (
        tokens := get_input_tokens(
            args_text=args.text,
            action_name="parse",
            separator=args.input_separator,
        )
    ) is None:
        return 1

    target_scheme = language.get_scheme(scheme_id)

    if args.intermediate:
        fields = target_scheme.intermediate_fields
        parse_fn = language.parse_to_intermediate
    else:
        fields = target_scheme.fields
        parse_fn = language.parse_to_scheme

    headers = [target_scheme.id, *fields]
    results: list[list[str]] = []
    append_result = results.append

    for token in tokens:
        try:
            parsed = parse_fn(token, scheme_id=scheme_id)
            append_result([token, *parsed.representation])
        except CoreError as e:
            print(tabulate(headers, results))
            print(f"Error parsing token {token!r}: {e}", file=sys.stderr)
            return 1

    print(tabulate(headers, results))

    return 0
