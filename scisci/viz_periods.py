"""Shared period contract for KRISS temporal visualizations.

The bins are contiguous and cover the observed corpus years. Keeping the
contract in one module prevents the alluvial, Sankey, and lecture copy from
silently using different denominators.
"""

PERIODS = ((0, 2004), (2005, 2009), (2010, 2014), (2015, 2019), (2020, 2030))
PERIOD_LABELS = ("~2004", "2005–09", "2010–14", "2015–19", "2020–")


def period_of(year):
    """Return the zero-based period index, or ``None`` outside the contract."""
    if year is None:
        return None
    for index, (start, end) in enumerate(PERIODS):
        if start <= year <= end:
            return index
    return None


def validate_periods():
    """Fail fast if future edits introduce gaps, overlaps, or label drift."""
    if len(PERIODS) != len(PERIOD_LABELS):
        raise ValueError("period bounds and labels differ in length")
    for previous, current in zip(PERIODS, PERIODS[1:]):
        if previous[1] + 1 != current[0]:
            raise ValueError(f"periods are not contiguous: {previous}, {current}")


validate_periods()
