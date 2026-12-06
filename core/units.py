"""Units of measurement and conversion to millimetres and pixels.

Project rule: internally everything is calculated in millimetres.
The user may enter values in another unit (e.g. inches),
but we convert them to mm as soon as they are read.
"""

MM_PER_INCH = 25.4

# How many millimetres one unit has.
# To add a new unit (e.g. centimetres), add one line: "cm": 10.0
UNITS = {
    "mm": 1.0,
    "in": MM_PER_INCH,
}


def check_unit(unit):
    """Raise an error if the unit is unknown."""
    if unit not in UNITS:
        known = ", ".join(UNITS)
        raise ValueError(f"Unknown unit '{unit}'. Available: {known}")


def to_mm(value, unit):
    """Convert a value in the given unit to millimetres."""
    check_unit(unit)
    return value * UNITS[unit]


def from_mm(value_mm, unit):
    """Convert millimetres to the given unit (e.g. to display a result)."""
    check_unit(unit)
    return value_mm / UNITS[unit]


def mm_to_px(value_mm, dpi):
    """The ONLY place where millimetres are converted to pixels.

    DPI = dots (pixels) per inch. An inch is 25.4 mm, so:
    pixels = mm / 25.4 * dpi
    """
    return round(value_mm / MM_PER_INCH * dpi)
