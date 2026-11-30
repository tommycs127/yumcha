"""CLI `export` subcommand for exporting conversion data to a TSV file."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from src.yumcha.cli.common import load_cli_language
from src.yumcha.utils.format import format_list

from ...exceptions import CoreError
from ...utils.progress_bar import ProgressBar

if TYPE_CHECKING:
    from collections.abc import Sequence
    from typing import Literal, Protocol

    from ..common import _CommonArgs

    class _ExportArgs(_CommonArgs, Protocol):
        """Protocol for parsed CLI arguments accepted by the `export` command."""

        export_directory: Path
        filename: str | None
        mode: Literal["parallel", "basic"]
        scheme_ids: Sequence[str] | None
        show_progress_bar: bool
        show_subprogress_bar: bool
        show_subprogress_desc: bool
        hash_length: int


DEFAULT_ENCODING = "utf-8"
DEFAULT_HASH_LENGTH = 8
MIN_HASH_LENGTH = 4


def register(subparser: argparse._SubParsersAction) -> None:
    """Register the `export` subcommand and its options on `subparsers`.

    Args:
        subparsers: Subparser action container from the top-level CLI parser.
    """
    parser = subparser.add_parser(
        "export",
        help="export conversion data to a TSV file",
        description="Export conversion data to a TSV file.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "When --filename is omitted, the file is named <language>.tsv for all "
            + "schemes or <language>_<hash>.tsv when --schemes is specified, where <hash> "
            + "is a short deterministic hash of the sorted scheme IDs so distinct scheme "
            + "selections do not overwrite each other."
        ),
    )

    parser.add_argument(
        "export_directory",
        type=Path,
        help="output directory path for the TSV file",
    )
    parser.add_argument(
        "-f",
        "--filename",
        dest="filename",
        default=None,
        help="output TSV file name",
    )
    parser.add_argument(
        "-m",
        "--mode",
        choices=["basic", "parallel"],
        default="parallel",
        help="export execution mode (default: parallel)",
    )
    parser.add_argument(
        "-s",
        "--scheme",
        "--schemes",
        dest="scheme_ids",
        nargs="+",
        default=None,
        help="scheme IDs to export (omit to export all)",
    )
    parser.add_argument(
        "--show-progress-bar",
        dest="show_progress_bar",
        action="store_true",
        help="display a progress bar during export",
    )
    parser.add_argument(
        "--show-subprogress-bar",
        dest="show_subprogress_bar",
        action="store_true",
        help="display a subprogress bar during export",
    )
    parser.add_argument(
        "--show-subprogress-desc",
        dest="show_subprogress_desc",
        action="store_true",
        help="set descriptions on the subprogress bar",
    )
    parser.add_argument(
        "--hash-length",
        dest="hash_length",
        type=int,
        default=DEFAULT_HASH_LENGTH,
        help=(
            "number of hex characters to keep in the scheme hash "
            + f"(default: {DEFAULT_HASH_LENGTH})"
        ),
    )

    parser.set_defaults(handler=run)


def _validate_language_identifier(language_id: str) -> str:
    """Validate that `language_id` is a non-empty identifier safe for filenames.

    Args:
        language_id: Candidate language identifier string.

    Returns:
        The validated `language_id` string.

    Raises:
        ValueError: If `language_id` is empty or not a valid Python identifier.
    """
    if not language_id or not language_id.isidentifier():
        raise ValueError(f"invalid language identifier {language_id!r}")

    return language_id


def resolve_scheme_ids(
    scheme_ids: Sequence[str] | None,
) -> list[str] | None:
    """Deduplicate and sort `scheme_ids` when specified.

    Args:
        scheme_ids: Optional sequence of scheme identifiers to export.

    Returns:
        Sorted list of unique scheme IDs, or `None` when `scheme_ids` is `None`.
    """
    return None if scheme_ids is None else sorted(set(scheme_ids))


def resolve_export_path(
    *,
    export_directory: Path,
    language_id: str,
    filename: str | None,
    scheme_ids: Sequence[str] | None,
    hash_length: int,
) -> Path:
    """Resolve the destination `.tsv` file path inside `export_directory`.

    Args:
        export_directory: Base directory where the output file will be written.
        language_id: Language identifier validated for filename safety.
        filename: Optional explicit filename override.
        scheme_ids: Normalized sequence of scheme IDs, or `None` for all
            schemes.
        hash_length: Number of hex characters to slice from the SHA-256
            digest of `scheme_ids`; clamped to `MIN_HASH_LENGTH` if smaller.

    Returns:
        Resolved output `Path` under `export_directory`.

    Raises:
        ValueError: If `language_id` is not a valid identifier.
    """
    hash_length = max(hash_length, MIN_HASH_LENGTH)

    safe_language = _validate_language_identifier(language_id)

    if filename:
        if not (safe_name := Path(filename).name).endswith(".tsv"):
            safe_name = f"{safe_name}.tsv"
        return export_directory / safe_name

    if scheme_ids is None:
        return export_directory / f"{safe_language}.tsv"

    payload = "\x00".join(scheme_ids)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:hash_length]
    return export_directory / f"{safe_language}_{digest}.tsv"


def run(args: _ExportArgs) -> int:
    """Execute the `export` subcommand to write scheme mappings to a TSV file.

    Args:
        args: Parsed arguments matching `_ExportArgs`.

    Returns:
        Exit status `0` on success, or `1` if options are invalid, input or
        language loading fails, or a token raises `CoreError`.
    """
    schemes = resolve_scheme_ids(args.scheme_ids)

    if (language := load_cli_language(args, schemes_to_load=schemes)) is None:
        return 1

    output_path = resolve_export_path(
        export_directory=args.export_directory,
        language_id=args.language_id,
        filename=args.filename,
        scheme_ids=schemes,
        hash_length=args.hash_length,
    )

    if args.mode == "basic":
        from ...exporters.tsv import export_language
    else:
        from ...exporters.tsv.multiprocessing import export_language

    try:
        export_language(
            language=language,
            output_path=str(output_path),
            progress_bar=ProgressBar if args.show_progress_bar else None,
            show_subprogress_bar=args.show_subprogress_bar,
            show_subprogress_desc=args.show_subprogress_desc,
        )
    except CoreError as e:
        formatted_list = (
            "all schemes"
            if schemes is None
            else f"schemes {format_list(schemes, conjunction='and')}"
        )
        print(
            f"Error exporting {formatted_list} for language {args.language_id!r}: "
            + f"{e}",
            file=sys.stderr,
        )
        return 1

    return 0
