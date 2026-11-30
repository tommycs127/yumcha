"""TSV resource loader functions for compiling languages, phonologies, and schemes."""

from __future__ import annotations

from importlib import resources
from pathlib import Path, PurePath
from typing import TYPE_CHECKING

from ...domain.builders import build_phonology, build_scheme
from ...language import Language
from ..exceptions import ParseError, ReadError
from .parsers import parse_phonology, parse_scheme
from .reader import read

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from importlib.resources.abc import Traversable

    from ...domain.models import Phonology, Scheme
    from ...domain.primitives.representation import (
        PhonologyRepresentation,
        SchemeRepresentation,
    )


def load_language(
    language_id: str,
    *,
    directory: str | Traversable | None = None,
    schemes_to_load: Sequence[str] | None = None,
    phonology_file_name: str = "phonology.tsv",
    phonology_encoding: str = "utf-8",
    phonology_newline: str = "",
    schemes_folder_name: str = "schemes",
    schemes_encoding: str = "utf-8",
    schemes_newline: str = "",
) -> Language[PhonologyRepresentation]:
    """Load a `Language` instance along with its phonology and selected schemes.

    Args:
        language_id: Identifier of the language directory to load.
        directory: Optional root directory or `Traversable` containing language
            specs. Defaults to `src.yumcha.data`.
        schemes_to_load: Sequence of scheme IDs to load. When `None`, loads all
            schemes found in `schemes_folder_name`. When empty, returns a
            `Language` with no schemes attached.
        phonology_file_name: Filename of the phonology TSV file inside the
            language directory. Defaults to `"phonology.tsv"`.
        phonology_encoding: Character encoding used when opening the phonology resource.
            Defaults to `"utf-8"`.
        phonology_newline: Newline mode passed when opening the phonology resource.
            Defaults to `""`.
        schemes_folder_name: Subdirectory name containing scheme TSV files.
            Defaults to `"schemes"`.
        schemes_encoding: Character encoding used when opening the scheme resources.
            Defaults to `"utf-8"`.
        schemes_newline: Newline mode passed when opening the scheme resources.
            Defaults to `""`.

    Returns:
        Populated `Language` instance containing the loaded phonology and
        requested schemes.

    Raises:
        ReadError: If reading a phonology or scheme TSV file fails with `OSError`.
        ParseError: If parsing or attaching a phonology or scheme fails
            validation.
    """
    if directory is None:
        directory = resources.files("src.yumcha.data")
    elif isinstance(directory, str):
        directory = Path(directory)

    language_directory = directory / language_id
    phonology_resource = language_directory / phonology_file_name

    try:
        phonology = load_phonology_from_tsv(
            phonology_resource,
            encoding=phonology_encoding,
            newline=phonology_newline,
        )
    except OSError as e:
        raise ReadError(phonology_file_name, e) from e
    except ValueError as e:
        raise ParseError(phonology_file_name, e) from e

    language = Language(phonology)
    load_all_schemes = schemes_to_load is None

    if not load_all_schemes and len(schemes_to_load) == 0:
        return language

    schemes_directory = language_directory / schemes_folder_name

    if schemes_directory.is_dir():
        for scheme_resource in schemes_directory.iterdir():
            if not scheme_resource.is_file():
                continue

            scheme_id = scheme_resource.name.rsplit(".", 1)[0]

            if not load_all_schemes and scheme_id not in schemes_to_load:
                continue

            try:
                scheme = load_scheme_from_tsv(
                    scheme_resource,
                    scheme_id=scheme_id,
                    encoding=schemes_encoding,
                    newline=schemes_newline,
                )
            except OSError as e:
                raise ReadError(scheme_resource.name, e) from e
            except (ValueError, TypeError) as e:
                raise ParseError(scheme_resource.name, e) from e

            try:
                language.add_scheme(scheme)
            except ValueError as e:
                raise ParseError(scheme_resource.name, e) from e

    return language


def _load_from_tsv[DataT, ReturnT](
    resource: str | Traversable,
    *,
    encoding: str,
    newline: str,
    id: str | None,
    id_fallback: Callable[[Traversable], str],
    parse_fn: Callable[[str, list[str], list[list[str]]], DataT],
    build_fn: Callable[[DataT], ReturnT],
    error_label: str,
) -> ReturnT:
    """Read, parse, and build a domain object from a TSV resource.

    Args:
        resource: Path or `Traversable` pointing to the TSV resource.
        encoding: Character encoding passed to the reader module.
        newline: Newline mode passed to the reader module.
        id: Explicit identifier to use, or `None` to derive one via `id_fallback`.
        id_fallback: Fallback callable deriving an identifier from `resource`
            when `id` is `None`.
        parse_fn: Parser converting `(resource_id, headers, data)` into spec
            data.
        build_fn: Builder converting parsed spec data into the target domain
            object.
        error_label: Label naming the source of the identifier in error
            messages when validation fails.

    Returns:
        Domain object returned by `build_fn`.

    Raises:
        ValueError: If the resolved identifier is empty or not a valid Python
            identifier, or if reading, parsing, or building fails validation.
    """
    resolved_resource: Traversable = (
        Path(resource) if isinstance(resource, str) else resource
    )
    resource_id = id if id is not None else id_fallback(resolved_resource)

    if not resource_id or not resource_id.isidentifier():
        raise ValueError(f"{error_label} {resource_id!r} must be a valid identifier")

    headers, data = read(
        resource,
        encoding=encoding,
        newline=newline,
    )
    parsed_data = parse_fn(resource_id, headers, data)
    return build_fn(parsed_data)


def load_phonology_from_tsv(
    resource: str | Traversable,
    *,
    encoding: str = "utf-8",
    newline: str = "",
    language_id: str | None = None,
) -> Phonology[PhonologyRepresentation]:
    """Load a `Phonology` instance from a TSV resource.

    Args:
        resource: Path or `Traversable` pointing to the phonology TSV file.
        encoding: Character encoding used when opening the resource. Defaults to `"utf-8"`.
        newline: Newline mode passed when opening the resource. Defaults to `""`.
        language_id: Optional language identifier. When `None`, inferred from
            the parent directory name of `resource`.

    Returns:
        Loaded `Phonology` instance.

    Raises:
        ValueError: If the language identifier is invalid or TSV parsing or
            building fails validation.
    """

    def id_fallback(resource: Traversable) -> str:
        return PurePath(str(resource)).parent.name

    return _load_from_tsv(
        resource,
        id=language_id,
        id_fallback=id_fallback,
        parse_fn=parse_phonology,
        build_fn=build_phonology,
        error_label="folder name",
        encoding=encoding,
        newline=newline,
    )


def load_scheme_from_tsv(
    resource: str | Traversable,
    *,
    encoding: str = "utf-8",
    newline: str = "",
    scheme_id: str | None = None,
) -> Scheme[SchemeRepresentation]:
    """Load a `Scheme` instance from a TSV resource.

    Args:
        resource: Path or `Traversable` pointing to the scheme TSV file.
        encoding: Character encoding used when opening the resource. Defaults to `"utf-8"`.
        newline: Newline mode passed when opening the resource. Defaults to `""`.
        scheme_id: Optional scheme identifier. When `None`, inferred from the
            filename of `resource` without its extension.

    Returns:
        Loaded `Scheme` instance.

    Raises:
        ValueError: If the scheme identifier is invalid or TSV parsing or
            building fails validation.
    """

    def id_fallback(resource: Traversable) -> str:
        return resource.name.rsplit(".", 1)[0]

    return _load_from_tsv(
        resource,
        id=scheme_id,
        id_fallback=id_fallback,
        parse_fn=parse_scheme,
        build_fn=build_scheme,
        error_label="file name",
        encoding=encoding,
        newline=newline,
    )
