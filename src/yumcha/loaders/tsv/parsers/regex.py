"""Regular expressions for validating scheme header identifiers and mappings."""

import re

ID_PATTERN = r"[^\d\W]\w*"
"""Regex pattern string matching Unicode-aware identifier names."""

SCHEME_HEADER_PATTERN = (
    rf"^\s*{ID_PATTERN}\s*=\s*{ID_PATTERN}\s*(,\s*{ID_PATTERN}\s*)*$"
)
"""Regex pattern string for scheme field mappings (`scheme_field = field1, field2`)."""

SCHEME_HEADER_RE = re.compile(SCHEME_HEADER_PATTERN)
"""Compiled regular expression matching scheme column header syntax."""
