"""CLI `convert` subcommand for translating text across schemes and intermediate forms."""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING

from ...exceptions import CoreError
from ..common import get_input_tokens, load_cli_language

if TYPE_CHECKING:
    from typing import Protocol

    from ...domain.primitives.representation import PhonologyRepresentation
    from ...language import Language
    from ..common import _CommonArgs

    class _ConvertArgs(_CommonArgs, Protocol):
        """Protocol for parsed arguments passed to the `convert` command."""

        from_scheme: str | None
        to_scheme: str | None
        input_separator: str
        output_separator: str
        text: list[str]


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `convert` subcommand and its options on `subparsers`.

    Args:
        subparsers: Subparser action container from the top-level CLI parser.
    """
    parser = subparsers.add_parser(
        "convert",
        help="convert text between schemes and the intermediate representation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Convert input text between schemes and the intermediate representation.\n"
            + "At least one of --from or --to must be specified:\n\n"
            + "  -f SCHEME             convert from SCHEME to intermediate\n"
            + "  -t SCHEME             convert from intermediate to SCHEME\n"
            + "  -f SRC -t DST         convert from SRC scheme to DST scheme"
        ),
    )

    parser.add_argument(
        "-f",
        "--from",
        dest="from_scheme",
        default=None,
        help="source scheme ID",
    )
    parser.add_argument(
        "-t",
        "--to",
        dest="to_scheme",
        default=None,
        help="target scheme ID",
    )
    parser.add_argument(
        "--input-separator",
        default=" ",
        help="literal delimiter between input tokens (default: space)",
    )
    parser.add_argument(
        "--output-separator",
        default=" ",
        help="delimiter between output tokens (default: space)",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="input text (reads from stdin if omitted)",
    )

    parser.set_defaults(handler=run)


def _convert_token(
    *,
    language: Language[PhonologyRepresentation],
    token: str,
    from_scheme: str | None,
    to_scheme: str | None,
) -> str:
    """Convert a single token according to `from_scheme` and `to_scheme`.

    Args:
        language: Loaded `Language` providing scheme conversion methods.
        token: Input token string to convert.
        from_scheme: Source scheme ID, or `None` to convert from the
            intermediate representation.
        to_scheme: Target scheme ID, or `None` to convert to the
            intermediate representation.

    Returns:
        Converted string representation for `token`.

    Raises:
        CoreError: If scheme conversion or intermediate resolution fails.
    """
    if from_scheme is None:
        assert to_scheme is not None
        result = language.convert_to_scheme(token, scheme_id=to_scheme)
    elif to_scheme is None:
        result = language.convert_to_intermediate(token, scheme_id=from_scheme)
    else:
        result = language.convert_scheme_to_scheme(
            token,
            from_scheme_id=from_scheme,
            to_scheme_id=to_scheme,
        )

    return str(result.representation)


def run(args: _ConvertArgs) -> int:
    """Execute the `convert` subcommand and print converted tokens.

    Args:
        args: Parsed arguments matching `_ConvertArgs`.

    Returns:
        Exit status `0` on success, or `1` if options are invalid, input or
        language loading fails, or a token raises `CoreError`.
    """
    if args.from_scheme is None and args.to_scheme is None:
        print("Specify at least one of --from or --to for convert.", file=sys.stderr)
        return 1

    schemes = (args.to_scheme, args.from_scheme)
    schemes_to_load = list(
        dict.fromkeys(scheme for scheme in schemes if scheme is not None)
    )

    if (language := load_cli_language(args, schemes_to_load=schemes_to_load)) is None:
        return 1

    if (
        tokens := get_input_tokens(
            args_text=args.text,
            action_name="convert",
            separator=args.input_separator,
        )
    ) is None:
        return 1

    results: list[str] = []
    append_result = results.append

    for token in tokens:
        try:
            append_result(
                _convert_token(
                    language=language,
                    token=token,
                    from_scheme=args.from_scheme,
                    to_scheme=args.to_scheme,
                )
            )
        except CoreError as e:
            print(f"Error converting token {token!r}: {e}", file=sys.stderr)
            return 1

    print(args.output_separator.join(results))
    return 0
