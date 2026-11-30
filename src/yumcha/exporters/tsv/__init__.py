"""Export language phonology and scheme mappings to Tab-Separated Values (TSV)."""

from __future__ import annotations

import csv
from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import product
from math import prod
from typing import TYPE_CHECKING

from ...exceptions import IntendedResolutionError
from ..domain.primitives.datacell import DataCell
from ..domain.wrappers.progress_bar import wrap_progress
from .helpers import join_combination

if TYPE_CHECKING:
    from ...domain.models.scheme import Scheme
    from ...domain.primitives.representation import (
        PhonologyRepresentation,
        SchemeRepresentation,
    )
    from ...language import Language
    from ..domain.wrappers.progress_bar import ProgressBarWrapper
    from .protocols import ConvertFn


def export_language(
    language: Language[PhonologyRepresentation],
    *,
    output_path: str,
    encoding: str = "utf-8",
    newline: str = "",
    progress_bar: ProgressBarWrapper | None = None,
    show_subprogress_bar: bool = True,
    show_subprogress_desc: bool = True,
) -> None:
    """Export a language's phonology combinations and registered schemes to TSV.

    Cross-joins `language.phonology.total_domains` against each registered
    scheme in `language`, collects formatted `DataCell` strings per intermediate
    form, and writes a tab-delimited table with header `[language.name, *scheme_ids]`.

    Progress bar is useful for displaying progress during large exports,
    but note that it slightly slow down performance.

    Args:
        language: Language instance providing the phonology and registered
            schemes to export.
        output_path: Destination file path for the UTF-8 TSV output.
        encoding: Character encoding used when writing the file. Defaults to `"utf-8"`.
        newline: Newline mode passed when writing the file. Defaults to `""`.
        progress_bar: Optional `tqdm`-compatible progress bar factory for scheme and
            combination progress tracking.
        show_subprogress_bar: Whether to pass `progress_bar` into
            `cross_join_scheme` for per-scheme combination progress. Defaults
            to `True`.
        show_subprogress_desc: Whether to set descriptions on inner combination
            progress bars. Defaults to `True`.

    Raises:
        RuntimeError: If an unexpected error occurs during intermediate-to-scheme
            conversion in `cross_join_scheme`.
        ValueError: If reverse conversion or cell collision validation fails in
            `cross_join_scheme`.
    """
    scheme_ids: list[str] = []
    append_scheme_id = scheme_ids.append

    rows: dict[str, list[str]] = defaultdict(list[str])

    phonology = language.phonology
    phonology_domains = [sorted(domain) for domain in phonology.total_domains]
    phonology_domain_lengths_product = prod(
        len(domain) for domain in phonology.total_domains
    )

    convert_to_intermediate = language.convert_to_intermediate
    convert_to_scheme = language.convert_to_scheme

    def scheme_desc_fn(scheme_id: str) -> str:
        """Return the progress bar description for `scheme_id`.

        Args:
            scheme_id: Identifier of the scheme currently being exported.

        Returns:
            Formatted progress description string.
        """
        return f"Exporting scheme {scheme_id!r}"

    subprogress_bar = progress_bar if show_subprogress_bar else None

    for scheme_id in wrap_progress(
        iterable=language.schemes,
        wrapper=progress_bar,
        desc=scheme_desc_fn,
    ):
        append_scheme_id(scheme_id)
        scheme = language.schemes[scheme_id]

        for intermediate, scheme_cell in cross_join_scheme(
            phonology_domains=phonology_domains,
            phonology_total=phonology_domain_lengths_product,
            scheme=scheme,
            convert_to_intermediate=convert_to_intermediate,
            convert_to_scheme=convert_to_scheme,
            progress_bar=subprogress_bar,
            show_desc=show_subprogress_desc,
        ).items():
            rows[intermediate].append(str(scheme_cell))

    with open(
        output_path,
        mode="w",
        encoding=encoding,
        newline=newline,
    ) as file:
        writer = csv.writer(file, delimiter="\t")
        writer.writerow([language.name, *scheme_ids])
        writer.writerows(
            [intermediate, *cell_strings] for intermediate, cell_strings in rows.items()
        )


def cross_join_scheme(
    *,
    phonology_domains: Iterable[Sequence[str]],
    phonology_total: int,
    scheme: Scheme[SchemeRepresentation],
    convert_to_intermediate: ConvertFn,
    convert_to_scheme: ConvertFn,
    progress_bar: ProgressBarWrapper | None = None,
    show_desc: bool = False,
) -> dict[str, DataCell]:
    """Cross-join phonology domains with a scheme and populate `DataCell`s.

    Iterates over the Cartesian product of `phonology_domains` to build
    `DataCell` entries via `convert_to_scheme`, then iterates over
    `scheme.domains` to attach reverse mappings via `convert_to_intermediate`
    for matching intermediate keys. Expected `IntendedResolutionError`s are
    ignored or produce an empty cell.

    Args:
        phonology_domains: Iterable of per-slot sequences forming the
            phonology domain product.
        phonology_total: Total number of combinations in the
            `phonology_domains` product.
        scheme: Target scheme specification providing `id` and `domains`.
        convert_to_intermediate: Callable converting `(scheme_str, scheme_id)`
            to a `Result` holding an intermediate representation.
        convert_to_scheme: Callable converting `(intermediate_str, scheme_id)`
            to a `Result` holding a scheme representation.
        progress_bar: Optional `tqdm`-style progress bar factory for combination
            loops.
        show_desc: Whether to display phase descriptions on combination
            progress bars. Defaults to `False`.

    Returns:
        Mapping from joined intermediate strings to populated `DataCell`
        instances.

    Raises:
        RuntimeError: If an unexpected exception occurs while converting an
            intermediate combination to the scheme.
        ValueError: If adding a reverse-converted scheme string to a `DataCell`
            raises `ValueError`.
    """
    _join_combination = join_combination

    cross_product: dict[str, DataCell] = {}
    DataCellFactory = DataCell

    scheme_id = scheme.id
    scheme_total = prod(len(domain) for domain in scheme.domains)

    for combination in wrap_progress(
        iterable=product(*phonology_domains),
        wrapper=progress_bar,
        total=phonology_total,
        desc="Processing intermediate combinations" if show_desc else None,
        leave=False,
    ):
        intermediate_str = _join_combination(combination)

        try:
            result = convert_to_scheme(intermediate_str, scheme_id=scheme_id)

            cell = DataCellFactory()
            cell.add_string(str(result.representation), result.directive)
        except IntendedResolutionError:
            cell = DataCellFactory()
        except Exception as e:
            raise RuntimeError(
                f"error occurred during processing combination {combination}: {e}"
            ) from e

        cross_product[intermediate_str] = cell

    for combination in wrap_progress(
        iterable=product(*scheme.domains),
        wrapper=progress_bar,
        total=scheme_total,
        desc="Processing scheme combinations" if show_desc else None,
        leave=False,
    ):
        scheme_str = _join_combination(combination)

        try:
            result = convert_to_intermediate(scheme_str, scheme_id=scheme_id)
        except IntendedResolutionError:
            continue

        intermediate_str = str(result.representation)

        try:
            if (cell := cross_product.get(intermediate_str)) is not None:
                cell.add_string(scheme_str, result.directive)
        except ValueError as e:
            raise ValueError(
                f"error occurred when converting string {scheme_str!r} "
                + f"from scheme {scheme_id!r} for intermediate {intermediate_str!r}: "
                + f"{e}"
            ) from e

    return cross_product
