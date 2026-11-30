"""Directional directives and direction sets for scheme pattern mappings."""

from .bases import DirectionalDirectiveMixin


class SchemeDirective(DirectionalDirectiveMixin):
    """Allowed directional directives between intermediate and scheme forms.

    Attributes:
        BIDIRECTIONAL: Mapping applies in both directions (`=`).
        FORWARD: Mapping applies only from intermediate to scheme (`>`).
        REVERSE: Mapping applies only from scheme to intermediate (`<`).
    """

    BIDIRECTIONAL = "="
    FORWARD = ">"
    REVERSE = "<"


class SchemeNegativeDirective(DirectionalDirectiveMixin):
    """Disallowed (negative) directional directives between intermediate and scheme forms.

    Attributes:
        BIDIRECTIONAL: Mapping is disallowed in both directions (`x=`).
        FORWARD: Mapping is disallowed only from intermediate to scheme (`x>`).
        REVERSE: Mapping is disallowed only from scheme to intermediate (`x<`).
    """

    BIDIRECTIONAL = "x="
    FORWARD = "x>"
    REVERSE = "x<"


FROM_INTERMEDIATE = TO_SCHEME = {SchemeDirective.BIDIRECTIONAL, SchemeDirective.FORWARD}
FROM_SCHEME = TO_INTERMEDIATE = {SchemeDirective.BIDIRECTIONAL, SchemeDirective.REVERSE}
