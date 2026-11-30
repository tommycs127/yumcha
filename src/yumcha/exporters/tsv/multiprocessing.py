"""Parallel export of language phonology and scheme mappings to TSV files.

Enumerates phonology and scheme domain combinations in bounded batches,
converts representations in both directions across worker processes, and
aggregates `DataCell` rows into a tab-separated output table. Each worker
reloads the language and scheme from TSV specifications so dynamically
generated representation classes and callables do not need to be pickled.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import islice, product
from math import prod
from pathlib import Path
from typing import TYPE_CHECKING

from ...exceptions import IntendedResolutionError
from ...loaders.tsv import load_language
from ..domain.primitives.datacell import DataCell
from ..domain.wrappers.progress_bar import wrap_progress
from .helpers import join_combination

if TYPE_CHECKING:
    from ...domain.models.scheme import Scheme
    from ...domain.primitives.directives import SchemeDirective
    from ...domain.primitives.representation import (
        PhonologyRepresentation,
        SchemeRepresentation,
    )
    from ...language import Language
    from ..domain.wrappers.progress_bar import ProgressBarWrapper


_WORKER_LANGUAGE: Language[PhonologyRepresentation] | None = None
_WORKER_SCHEME_ID: str | None = None


def _init_worker(
    language_id: str,
    scheme_id: str,
    data_directory: str | None,
    phonology_file_name: str,
    schemes_folder_name: str,
) -> None:
    """Initialize per-process language and scheme state from TSV sources.

    Args:
        language_id: Identifier of the language to load.
        scheme_id: Identifier of the scheme to load.
        data_directory: Optional directory containing language TSV files, or
            `None` to use package resources.
        phonology_file_name: Filename of the phonology TSV file.
        schemes_folder_name: Folder name containing scheme TSV files.

    Raises:
        ReadError: If a required TSV resource cannot be read.
        ParseError: If a TSV resource cannot be parsed or compiled.
    """
    global _WORKER_LANGUAGE
    global _WORKER_SCHEME_ID

    _WORKER_LANGUAGE = load_language(
        language_id,
        schemes_to_load=[scheme_id],
        directory=data_directory,
        phonology_file_name=phonology_file_name,
        schemes_folder_name=schemes_folder_name,
    )
    _WORKER_SCHEME_ID = scheme_id


def _iter_batches(
    iterable: Iterable[tuple[str, ...]],
    batch_size: int,
) -> Iterator[list[tuple[str, ...]]]:
    """Yield bounded batches of up to `batch_size` tuples from `iterable`.

    Args:
        iterable: Source iterable yielding token tuples.
        batch_size: Maximum number of items per batch.

    Yields:
        Lists of up to `batch_size` tuples consumed lazily from `iterable`.
    """
    iterator = iter(iterable)

    while batch := list(islice(iterator, batch_size)):
        yield batch


def _batch_count(total: int, batch_size: int) -> int:
    """Return the ceiling batch count for `total` items at `batch_size`.

    Args:
        total: Total number of items.
        batch_size: Maximum items per batch.

    Returns:
        Number of batches needed for `total` items, or `0` when `total == 0`.

    Raises:
        ZeroDivisionError: If `batch_size` is `0`.
    """
    return (total + batch_size - 1) // batch_size


def _worker_forward(
    combinations: list[tuple[str, ...]],
) -> list[tuple[str, str | None, SchemeDirective | None]]:
    """Convert phonology combinations to scheme representations in a worker.

    Args:
        combinations: Batch of phonology slot combinations to convert.

    Returns:
        List of `(intermediate_str, scheme_str, directive)` tuples, with
        `scheme_str` and `directive` set to `None` when conversion raises
        `IntendedResolutionError`.

    Raises:
        RuntimeError: If `_init_worker` has not populated worker state or if an
            unexpected conversion exception occurs.
    """
    if _WORKER_LANGUAGE is None or _WORKER_SCHEME_ID is None:
        raise RuntimeError("Worker has not been initialized.")

    _join_combination = join_combination

    results: list[tuple[str, str | None, SchemeDirective | None]] = []

    for combination in combinations:
        intermediate_str = _join_combination(combination)

        try:
            result = _WORKER_LANGUAGE.convert_to_scheme(
                intermediate_str,
                scheme_id=_WORKER_SCHEME_ID,
            )
            results.append(
                (
                    intermediate_str,
                    str(result.representation),
                    result.directive,
                )
            )
        except IntendedResolutionError:
            results.append((intermediate_str, None, None))
        except Exception as e:
            raise RuntimeError(
                f"Error processing phonology combination {combination!r}: {e}"
            ) from e

    return results


def _worker_reverse(
    combinations: list[tuple[str, ...]],
) -> list[tuple[str, str, SchemeDirective]]:
    """Convert scheme combinations back to intermediate strings in a worker.

    Args:
        combinations: Batch of scheme slot combinations to convert.

    Returns:
        List of `(intermediate_str, scheme_str, directive)` tuples for
        combinations that convert without raising `IntendedResolutionError`.

    Raises:
        RuntimeError: If `_init_worker` has not populated worker state or if an
            unexpected conversion exception occurs.
    """
    if _WORKER_LANGUAGE is None or _WORKER_SCHEME_ID is None:
        raise RuntimeError("Worker has not been initialized.")

    _join_combination = join_combination

    results: list[tuple[str, str, SchemeDirective]] = []

    for combination in combinations:
        scheme_str = _join_combination(combination)

        try:
            result = _WORKER_LANGUAGE.convert_to_intermediate(
                scheme_str,
                scheme_id=_WORKER_SCHEME_ID,
            )
        except IntendedResolutionError:
            continue
        except Exception as e:
            raise RuntimeError(
                f"Error processing scheme combination {combination!r}: {e}"
            ) from e

        results.append(
            (
                str(result.representation),
                scheme_str,
                result.directive,
            )
        )

    return results


def export_language(
    language: Language[PhonologyRepresentation],
    *,
    output_path: str,
    progress_bar: ProgressBarWrapper | None = None,
    show_subprogress_bar: bool = True,
    show_subprogress_desc: bool = True,
    max_workers: int | None = None,
    batch_size: int = 2_000,
    data_directory: str | Path | None = None,
    phonology_file_name: str = "phonology.tsv",
    schemes_folder_name: str = "schemes",
) -> None:
    """Export `language` phonology and registered schemes to a UTF-8 TSV file.

    Processes each registered scheme in parallel batches via
    `cross_join_scheme`, collects formatted `DataCell` values per
    intermediate representation, and writes `[language.name, *scheme_ids]`
    followed by each intermediate row.

    Progress bar is useful for displaying progress during large exports,
    but note that it may slow down performance.

    Args:
        language: Compiled `Language` providing the phonology and registered
            schemes.
        output_path: Destination file path for the output TSV table.
        progress_bar: Optional `tqdm`-style progress bar factory.
        show_subprogress_bar: Whether to pass `progress_bar` into
            `cross_join_scheme` for batch progress. Defaults to `True`.
        show_subprogress_desc: Whether to show descriptions on batch progress
            bars. Defaults to `True`.
        max_workers: Maximum worker processes for `ProcessPoolExecutor`, or
            `None` for the executor default.
        batch_size: Maximum combinations per worker batch. Must be at least
            `1`. Defaults to `2_000`.
        data_directory: Root directory containing language TSV files, or
            `None` to use package resources.
        phonology_file_name: Filename of the phonology TSV file. Defaults to
            `"phonology.tsv"`.
        schemes_folder_name: Folder name containing scheme TSV files. Defaults
            to `"schemes"`.

    Raises:
        ValueError: If `batch_size` is less than `1` or a `DataCell` rejects a
            converted string.
        RuntimeError: If an unexpected conversion error occurs in a worker.
        OSError: If `output_path` cannot be opened or written.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    scheme_ids: list[str] = []
    rows: dict[str, list[str]] = defaultdict(list)

    phonology = language.phonology
    phonology_domains = [sorted(domain) for domain in phonology.total_domains]
    phonology_total = prod(len(domain) for domain in phonology.total_domains)

    language_id = phonology.id

    # ProcessPoolExecutor arguments must be serializable.
    directory_arg = str(data_directory) if data_directory is not None else None

    def scheme_desc_fn(scheme_id: str) -> str:
        return f"Exporting scheme {scheme_id!r}"

    subprogress_bar = progress_bar if show_subprogress_bar else None

    for scheme_id in wrap_progress(
        iterable=language._schemes,
        wrapper=progress_bar,
        desc=scheme_desc_fn,
    ):
        scheme_ids.append(scheme_id)
        scheme = language._schemes[scheme_id]

        cross_product = cross_join_scheme(
            language_id=language_id,
            data_directory=directory_arg,
            phonology_file_name=phonology_file_name,
            schemes_folder_name=schemes_folder_name,
            phonology_domains=phonology_domains,
            phonology_total=phonology_total,
            scheme=scheme,
            progress_bar=subprogress_bar,
            show_desc=show_subprogress_desc,
            max_workers=max_workers,
            batch_size=batch_size,
        )

        for intermediate, scheme_cell in cross_product.items():
            rows[intermediate].append(str(scheme_cell))

    with open(
        output_path,
        mode="w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.writer(file, delimiter="\t")
        writer.writerow([language.name, *scheme_ids])
        writer.writerows(
            [intermediate, *cell_strings] for intermediate, cell_strings in rows.items()
        )


def cross_join_scheme(
    *,
    language_id: str,
    data_directory: str | None,
    phonology_file_name: str,
    schemes_folder_name: str,
    phonology_domains: Iterable[Sequence[str]],
    phonology_total: int,
    scheme: Scheme[SchemeRepresentation],
    progress_bar: ProgressBarWrapper | None = None,
    show_desc: bool = False,
    max_workers: int | None = None,
    batch_size: int = 2_000,
) -> dict[str, DataCell]:
    """Cross-join phonology and scheme combinations in worker processes.

    Runs a forward pass over `product(*phonology_domains)` to create a
    `DataCell` for every joined intermediate string, then runs a reverse pass
    over `product(*scheme.domains)` to attach reverse-converted scheme strings
    to matching intermediate `DataCell`s.

    Args:
        language_id: Identifier of the language loaded in each worker.
        data_directory: Optional directory containing language TSV files, or
            `None` to use package resources.
        phonology_file_name: Filename of the phonology TSV file.
        schemes_folder_name: Folder name containing scheme TSV files.
        phonology_domains: Per-slot sequences of phonology domain symbols.
        phonology_total: Total combination count for `phonology_domains`.
        scheme: Target scheme providing `id` and `domains`.
        progress_bar: Optional `tqdm`-style progress bar factory.
        show_desc: Whether to show pass descriptions on batch progress bars.
            Defaults to `False`.
        max_workers: Maximum worker processes for `ProcessPoolExecutor`, or
            `None` for the executor default.
        batch_size: Maximum combinations per worker batch. Must be at least
            `1`. Defaults to `2_000`.

    Returns:
        Mapping from joined intermediate strings to populated `DataCell`s.

    Raises:
        ValueError: If `batch_size` is less than `1` or a `DataCell` rejects a
            converted string.
        RuntimeError: If an unexpected conversion error occurs in a worker.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    phonology_domains = tuple(tuple(domain) for domain in phonology_domains)

    cross_product: dict[str, DataCell] = {}
    scheme_id = scheme.id
    scheme_total = prod(len(domain) for domain in scheme.domains)

    phonology_batches = _iter_batches(
        product(*phonology_domains),
        batch_size,
    )
    scheme_batches = _iter_batches(
        product(*scheme.domains),
        batch_size,
    )

    phonology_batch_total = _batch_count(phonology_total, batch_size)
    scheme_batch_total = _batch_count(scheme_total, batch_size)

    with ProcessPoolExecutor(
        max_workers=max_workers,
        initializer=_init_worker,
        initargs=(
            language_id,
            scheme_id,
            data_directory,
            phonology_file_name,
            schemes_folder_name,
        ),
    ) as executor:
        forward_results = executor.map(
            _worker_forward,
            wrap_progress(
                iterable=phonology_batches,
                wrapper=progress_bar,
                total=phonology_batch_total,
                desc=("Processing intermediate combinations" if show_desc else None),
                leave=False,
            ),
            chunksize=1,
        )

        for batch_results in forward_results:
            for intermediate_str, scheme_str, directive in batch_results:
                cell = DataCell()

                if scheme_str is not None and directive is not None:
                    cell.add_string(scheme_str, directive)

                cross_product[intermediate_str] = cell

        reverse_results = executor.map(
            _worker_reverse,
            wrap_progress(
                iterable=scheme_batches,
                wrapper=progress_bar,
                total=scheme_batch_total,
                desc=("Processing scheme combinations" if show_desc else None),
                leave=False,
            ),
            chunksize=1,
        )

        for batch_results in reverse_results:
            for intermediate_str, scheme_str, directive in batch_results:
                cell = cross_product.get(intermediate_str)

                if cell is None:
                    continue

                try:
                    cell.add_string(scheme_str, directive)
                except ValueError as e:
                    raise ValueError(
                        f"Error converting string {scheme_str!r} "
                        f"from scheme {scheme_id!r} "
                        f"for intermediate {intermediate_str!r}: {e}"
                    ) from e

    return cross_product
