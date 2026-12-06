"""Document and paper format definitions.

This is DATA only, no logic. Each size is stored in its "natural" unit
(35x45 in mm, 4x6 in inches), and the Size class converts it to mm.

NOTE: verify document sizes and requirements on official government websites.
The head-related fields are intentionally left empty (None) to be filled in.
"""

from dataclasses import dataclass

from core.units import to_mm


@dataclass(frozen=True)
class Size:
    """A rectangle: width x height in the given unit ("mm" or "in")."""

    width: float
    height: float
    unit: str = "mm"

    @property
    def width_mm(self):
        return to_mm(self.width, self.unit)

    @property
    def height_mm(self):
        return to_mm(self.height, self.unit)

    def __str__(self):
        # Readable form, e.g. "35x45 mm" or "4x6 in". The "g" format drops a needless ".0".
        return f"{self.width:g}x{self.height:g} {self.unit}"


@dataclass(frozen=True)
class DocumentFormat:
    """Format of an ID / passport / visa photo."""

    description: str
    size: Size
    # Head size requirements (in mm). Fill them in from the official
    # guidelines. None = not set.
    head_height_min_mm: float = None
    head_height_max_mm: float = None


@dataclass(frozen=True)
class DocumentTemplate:
    """Official guidelines for one document: its size and a head outline."""

    label: str      # short text for drop-down lists
    document: str   # key in DOCUMENTS: the photo size of this document


# Dictionary key = the name you pass to the --document option.
DOCUMENTS = {
    "35x45": DocumentFormat(
        description="ID card / passport / visa (common 35x45 mm size)",
        size=Size(35, 45, "mm"),
    ),
    "2x2in": DocumentFormat(
        description="2x2 inch format (e.g. US passport)",
        size=Size(2, 2, "in"),
    ),
}

# Documents with a head outline traced from the official example.
# Dictionary key = the template file name in templates/ (without .json).
DOCUMENT_TEMPLATES = {
    "pl-id-35x45": DocumentTemplate(label="PL ID card / passport (35x45 mm)",
                                    document="35x45"),
    "us-2x2in": DocumentTemplate(label="US passport (2x2 in)", document="2x2in"),
}

# Papers. Note: "10x15" photo paper is often 102x152 mm in practice,
# i.e. 4x6 inches. That is why both versions exist: nominal mm and inch.
PAPERS = {
    "10x15": Size(100, 150, "mm"),
    "9x13": Size(90, 130, "mm"),
    "13x18": Size(130, 180, "mm"),
    "A6": Size(105, 148, "mm"),
    "A5": Size(148, 210, "mm"),
    "A4": Size(210, 297, "mm"),
    "3.5x5in": Size(3.5, 5, "in"),
    "4x6in": Size(4, 6, "in"),
    "5x7in": Size(5, 7, "in"),
    "letter": Size(8.5, 11, "in"),
}


def parse_size(text, unit):
    """Turn text like "35x45" into a Size in the given unit.

    Also accepts a decimal comma ("1,5x2") and a capital X.
    """
    parts = text.lower().replace(",", ".").split("x")
    if len(parts) != 2:
        raise ValueError(f"Invalid size '{text}', expected e.g. 35x45")
    try:
        width = float(parts[0])
        height = float(parts[1])
    except ValueError:
        raise ValueError(f"Invalid size '{text}', expected numbers, e.g. 35x45")
    if width <= 0 or height <= 0:
        raise ValueError(f"Dimensions must be positive: '{text}'")
    return Size(width, height, unit)


def find_document(name, unit):
    """Return a document format: from DOCUMENTS or a custom "WxH" size."""
    if name in DOCUMENTS:
        return DOCUMENTS[name]
    size = parse_size(name, unit)
    return DocumentFormat(description=f"Custom size {size}", size=size)


def find_paper(name, unit):
    """Return a paper size: from PAPERS or a custom "WxH" size."""
    if name in PAPERS:
        return PAPERS[name]
    return parse_size(name, unit)
