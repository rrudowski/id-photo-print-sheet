"""Sheet geometry: how many photos fit and where to place them.

Pure math: no Pillow and no GIMP, only the standard library.
This way the same code serves both the CLI script and the GIMP plug-in.
All input dimensions are in millimetres.
"""

import math
from dataclasses import dataclass

from core.units import mm_to_px

# A small allowance for floating-point rounding errors,
# e.g. so that 3 x 50 mm on 150 mm paper is guaranteed to "fit".
EPSILON = 1e-9

ORIENTATIONS = ("auto", "portrait", "landscape")

# Where to place the grid of photos on the paper:
#   corner   - top-left corner (photos stick together, fewest cuts)
#   center   - centered on both axes
#   center-x - centered horizontally, at the top
#   center-y - centered vertically, at the left
#   auto     - corner when there is no gap and no cut lines, otherwise center
ALIGNMENTS = ("auto", "corner", "center", "center-x", "center-y")


def resolve_align(align, gap, cut_lines):
    """Turn "auto" into a concrete alignment. Other values are returned unchanged."""
    if align not in ALIGNMENTS:
        raise ValueError(f"Alignment must be one of: {', '.join(ALIGNMENTS)}")
    if align != "auto":
        return align
    # Without a gap and cut lines, the photos form one solid block.
    # In a corner it needs only 2 cuts to separate it from the paper.
    if gap == 0 and not cut_lines:
        return "corner"
    return "center"


@dataclass
class Layout:
    """Calculation result: paper size and photo positions (all in mm)."""

    orientation: str      # "portrait" or "landscape"
    paper_width: float    # paper width after rotation
    paper_height: float
    photo_width: float
    photo_height: float
    gap: float
    columns: int
    rows: int
    positions: list       # list of (x, y) top-left photo corners, in mm

    @property
    def count(self):
        return self.columns * self.rows


def count_in_line(available, item, gap):
    """How many items of length `item` fit into length `available`.

    The gap is only BETWEEN items, so n items take up:
    n * item + (n - 1) * gap. Rearranged:
    n <= (available + gap) / (item + gap)
    """
    if available + EPSILON < item:
        return 0
    return math.floor((available + gap) / (item + gap) + EPSILON)


def grid_for_paper(paper_w, paper_h, photo_w, photo_h, gap, margin):
    """Return (columns, rows) for paper in one specific orientation."""
    usable_w = paper_w - 2 * margin
    usable_h = paper_h - 2 * margin
    columns = count_in_line(usable_w, photo_w, gap)
    rows = count_in_line(usable_h, photo_h, gap)
    return columns, rows


def compute_layout(paper_w, paper_h, photo_w, photo_h,
                   gap=0.0, margin=0.0, orientation="auto", align="center"):
    """Calculate the best arrangement of photos on the paper.

    paper_w, paper_h  - paper size in mm (order does not matter)
    photo_w, photo_h  - size of one photo in mm
    gap               - gap between photos in mm
    margin            - margin from each paper edge in mm
    orientation       - "auto", "portrait" or "landscape"
    align             - one of ALIGNMENTS except "auto" (see resolve_align)
    """
    if orientation not in ORIENTATIONS:
        raise ValueError(f"Orientation must be one of: {', '.join(ORIENTATIONS)}")
    if align not in ALIGNMENTS or align == "auto":
        raise ValueError("Alignment must be corner, center, center-x or center-y "
                         "(use resolve_align() for auto)")
    if min(paper_w, paper_h, photo_w, photo_h) <= 0:
        raise ValueError("Paper and photo dimensions must be positive")
    if gap < 0 or margin < 0:
        raise ValueError("Gap and margin cannot be negative")

    # Two possible paper orientations: portrait (taller than wide) and landscape.
    short, long_ = sorted((paper_w, paper_h))
    candidates = {
        "portrait": (short, long_),
        "landscape": (long_, short),
    }
    if orientation != "auto":
        candidates = {orientation: candidates[orientation]}

    # Pick the orientation with the most copies.
    # On a tie the first one wins, i.e. portrait.
    best = None
    for name, (w, h) in candidates.items():
        columns, rows = grid_for_paper(w, h, photo_w, photo_h, gap, margin)
        if best is None or columns * rows > best[3] * best[4]:
            best = (name, w, h, columns, rows)

    name, w, h, columns, rows = best
    if columns * rows == 0:
        raise ValueError(
            "No photo fits on the paper. "
            "Check the sizes and margin, or choose a larger paper."
        )

    # Place the whole grid: centered on an axis, or pushed to the margin (top/left).
    grid_w = columns * photo_w + (columns - 1) * gap
    grid_h = rows * photo_h + (rows - 1) * gap
    if align in ("center", "center-x"):
        start_x = (w - grid_w) / 2
    else:
        start_x = margin
    if align in ("center", "center-y"):
        start_y = (h - grid_h) / 2
    else:
        start_y = margin

    positions = []
    for row in range(rows):
        for col in range(columns):
            x = start_x + col * (photo_w + gap)
            y = start_y + row * (photo_h + gap)
            positions.append((x, y))

    return Layout(name, w, h, photo_w, photo_h, gap, columns, rows, positions)


def assign_people(columns, rows, people):
    """Decide which person (photo) goes into which place of the grid.

    Places are filled column by column, from left to right (top to bottom
    inside a column), so each person's copies lie next to each other.
    If the places do not divide evenly, the first people get one copy more,
    e.g. 8 places for 3 people -> 3, 3, 2.

    Returns a list of person numbers (0 = first photo) in the same order
    as layout.positions (row by row).
    """
    total = columns * rows
    if people < 1:
        raise ValueError("At least one photo is needed")
    if people > total:
        raise ValueError(f"Too many photos: {people} people, but only {total} "
                         f"places on the sheet")

    # divmod gives the result and the remainder of integer division: divmod(8, 3) == (2, 2)
    base, extra = divmod(total, people)
    counts = [base + 1 if person < extra else base for person in range(people)]

    owners = [None] * total
    person = 0
    used = 0
    for col in range(columns):
        for row in range(rows):
            # positions are stored row by row, so this is the index of (col, row)
            owners[row * columns + col] = person
            used += 1
            if used == counts[person]:
                person += 1
                used = 0
    return owners


def positions_px(layout, dpi):
    """Photo positions in pixels (list of (x, y)), in the same order as layout.positions.

    We do NOT round each position separately: that could leave a 1 px white line
    between photos that should touch. Instead we step by the photo size already
    rounded to pixels, so neighbouring photos always fit together exactly.
    """
    photo_w = mm_to_px(layout.photo_width, dpi)
    photo_h = mm_to_px(layout.photo_height, dpi)
    gap = mm_to_px(layout.gap, dpi)
    first_x, first_y = layout.positions[0]
    start_x = mm_to_px(first_x, dpi)
    start_y = mm_to_px(first_y, dpi)

    positions = []
    for row in range(layout.rows):
        for col in range(layout.columns):
            positions.append((start_x + col * (photo_w + gap),
                              start_y + row * (photo_h + gap)))
    return positions


def cut_lines_px(layout, dpi):
    """Cut line positions in pixels: (x_list, y_list).

    Each line sits right NEXT TO a photo edge, on its outer side:
    left edge -> the pixel before the photo, right edge -> the first pixel after it.
    Lines run across the whole sheet, so they are also visible in the margins.
    """
    photo_w = mm_to_px(layout.photo_width, dpi)
    photo_h = mm_to_px(layout.photo_height, dpi)
    paper_w = mm_to_px(layout.paper_width, dpi)
    paper_h = mm_to_px(layout.paper_height, dpi)

    xs = set()
    ys = set()
    for x, y in positions_px(layout, dpi):
        xs.add(x - 1)
        xs.add(x + photo_w)
        ys.add(y - 1)
        ys.add(y + photo_h)

    # Drop lines that would fall outside the sheet (when a photo touches the edge).
    xs = sorted(x for x in xs if 0 <= x < paper_w)
    ys = sorted(y for y in ys if 0 <= y < paper_h)
    return xs, ys
