"""CLI `tokenize` subcommand for segmenting text into phonetic or scheme slots."""

from __future__ import annotations

import argparse
import sys
from typing import TYPE_CHECKING

from ...utils.format import format_list, tabulate
from ..common import get_input_tokens, load_cli_language

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from typing import Protocol

    from ...domain.primitives.representation import (
        PhonologyRepresentation,
        SchemeRepresentation,
    )
    from ..common import _CommonArgs

    class _TokenizeArgs(_CommonArgs, Protocol):
        """Protocol for parsed arguments passed to the `tokenize` command."""

        scheme_id: str | None
        input_separator: str
        text: list[str]


def register(subparsers: argparse._SubParsersAction) -> None:
    """Register the `tokenize` subcommand and its options on `subparsers`.

    Args:
        subparsers: Subparser action container from the top-level CLI parser.
    """
    parser = subparsers.add_parser(
        "tokenize",
        help="segment text into phonetic or scheme slots",
        description="Segment input text into phonetic or scheme slots.",
    )

    parser.add_argument(
        "-s",
        "--scheme",
        dest="scheme_id",
        default=None,
        help="target Scheme ID (omit to tokenize as the intermediate representation)",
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


def _collect_rows(
    *,
    tokens: Sequence[str],
    tokenize_fn: Callable[
        [str], Sequence[PhonologyRepresentation | SchemeRepresentation]
    ],
) -> list[list[str]]:
    """Collect `[token, *slots]` rows for every segmentation of each token.

    Args:
        tokens: Non-empty sequence of input tokens to segment.
        tokenize_fn: Callable accepting a single token string and yielding or
            returning slot sequences for each valid segmentation.

    Returns:
        List of rows where each row starts with the original token followed by
        its slot values.
    """
    rows: list[list[str]] = []
    append_row = rows.append

    for token in tokens:
        for tokenized in tokenize_fn(token):
            append_row([token, *tokenized])

    return rows


def run(args: _TokenizeArgs) -> int:
    """Execute the `tokenize` subcommand and print tab-separated segmentations.

    Args:
        args: Parsed arguments matching `_TokenizeArgs`.

    Returns:
        Exit status `0` on success, or `1` if input or language loading fails,
        or if `args.scheme` is not registered on the loaded language.
    """
    if (
        tokens := get_input_tokens(
            args_text=args.text,
            action_name="tokenize",
            separator=args.input_separator,
        )
    ) is None:
        return 1

    if (scheme_id := args.scheme_id) is None:
        if (language := load_cli_language(args, schemes_to_load=[])) is None:
            return 1

        headers = [language.name, *language.phonology.fields]
        rows = _collect_rows(
            tokens=tokens,
            tokenize_fn=language.tokenize_to_intermediate,
        )
        empty_message = (
            "No result found for tokenizing intermediate strings "
            + format_list(tokens, conjunction="and")
        )

    else:
        if (language := load_cli_language(args, schemes_to_load=[scheme_id])) is None:
            return 1

        def tokenize_to_scheme(token: str) -> Sequence[SchemeRepresentation]:
            return language.tokenize_to_scheme(token, scheme_id=scheme_id)

        target_scheme = language.get_scheme(scheme_id)

        headers = [target_scheme.id, *target_scheme.fields]
        rows = _collect_rows(
            tokens=tokens,
            tokenize_fn=tokenize_to_scheme,
        )
        empty_message = (
            "No result found for tokenizing strings "
            + f"{format_list(tokens, conjunction='and')} for scheme {scheme_id!r}"
        )

    if not rows:
        print(empty_message, file=sys.stderr)
        return 1

    print(tabulate(headers, rows))
    return 0
