"""Make a head outline template (JSON) from an official example image.

The template is drawn over the preview in the GIMP plug-in: the person's
outline (head, hair, ears, neck, shoulders), the eye centers, the nose, the mouth
and the jaw line. It helps to place the face in the frame the same way as in the
official example.

All coordinates in the JSON are FRACTIONS of the photo (0 = left/top edge,
1 = right/bottom edge), so they fit any frame size.

Usage (the official images are not stored in this repository, download them first;
the URLs are in PROFILES below):
    python tools/trace_template.py pl-id-35x45 example.jpg
    python tools/trace_template.py us-2x2in dimensions-inch.gif
The result goes to templates/<name>.json.

What is found automatically and what was measured by hand:
- outline: automatic, every pixel that clearly differs from the background
- eyes:    pl - automatic (center of the dark iris pixels near a hand-measured spot),
           us - measured by hand (the drawing has eyelids, no iris)
- nose, mouth and jaw line: measured by hand on the image, zoomed in with a grid

Everything is made symmetric: the RIGHT half (in the PL photo the hair on the left
side is combed over) is mirrored onto the left half, around the photo's middle line.
"""

import json
import sys
from datetime import date
from pathlib import Path

from PIL import Image

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def brightness(pixel):
    return sum(pixel[:3]) / 3


def pl_is_person(px, x, y):
    # The background is about 245-255, the hair edges and skin are clearly darker.
    return brightness(px[x, y]) < 228


def us_is_person(px, x, y):
    # A drawing: the background is light violet (238, 233, 238), the figure is grey
    # (about 221) with darker lines. Black pixels (about 32) belong to the text.
    return 60 < brightness(px[x, y]) < 230


def us_dimension_rows(px):
    """Rows with a horizontal dimension line (eye level, top of the head, chin).

    These lines come in from outside the photo, so we look for dark pixels just
    left and right of the frame. Such rows are left out of the outline; the
    smoothing fills the gap.
    """
    return {y for y in range(24, 177)
            # x 120-121: between the text on the left and the frame,
            # x 277-283: between the frame and the vertical arrow on the right
            if any(brightness(px[x, y]) < 170 for x in (120, 121, 277, 278, 279, 280,
                                                         281, 282, 283))}


# One profile per official example. Pixel coordinates are in the downloaded image.
PROFILES = {
    "pl-id-35x45": {
        "description": "Polish ID card / passport, 35x45 mm",
        "document_mm": [35, 45],
        "source": {
            "url": "https://www.gov.pl/photo/9d4ab9ae-dc84-495d-a1e7-16772d26c8b0",
            "description": "gov.pl: example of a correct photo for a Polish ID card / passport",
            "downloaded": "2026-12-02",
        },
        # The photo is the whole 198x255 px image (ratio 0.776, 35x45 mm is 0.778).
        # A 7 px green frame is drawn OVER its edges, so the person is only looked
        # for inside it.
        "frame": (0, 0, 198, 255),
        "border": 7,
        "is_person": pl_is_person,
        "right_eye_guess": (128, 130),
        "nose": [(77, 157), (75, 164), (78, 169), (85, 171), (90, 173), (95, 174),
                 (100, 173), (106, 171), (113, 169), (116, 164), (114, 157)],
        # upper and lower edge of the lips, both from the left corner to the right one
        "mouth_upper": [(73, 193), (80, 190), (86, 187.5), (91, 187.5), (95, 189),
                        (99, 187.5), (105, 187.5), (113, 189.5), (122, 192.5)],
        "mouth_lower": [(73, 193), (77, 198.5), (84, 202), (92, 203.5), (100, 203.5),
                        (108, 202), (116, 198), (122, 192.5)],
        # jaw line from left to right, the lowest point is the chin
        "jaw": [(57, 203), (63, 211), (71, 217), (80, 222), (88, 224.5), (95, 225),
                (103, 224.5), (111, 222), (120, 217), (128, 211), (135, 203)],
    },
    "us-2x2in": {
        "description": "US passport, 2x2 in",
        "document_in": [2, 2],
        "source": {
            "url": "https://webarchive.library.unt.edu/web/20130213211201im_/"
                   "http://www.travel.state.gov/images/photo_reqs/dimensions-inch.gif",
            "description": "travel.state.gov (2013 archive): photo composition template, "
                           "a drawing with the 2x2 in frame and size requirements",
            "downloaded": "2026-12-02",
        },
        # The 2x2 in photo is the square with a 1 px teal line around it,
        # the rest of the 377x185 px image is dimension lines and text.
        "frame": (122, 24, 275, 177),
        "border": 1,
        "is_person": us_is_person,
        "skip_rows": us_dimension_rows,
        "right_eye": (210.5, 83),
        "nose": [(192.9, 96.4), (195.5, 98.5), (198.5, 99.3), (201.5, 98.5), (204.2, 96.4)],
        "mouth_upper": [(190.2, 107.3), (194.3, 107.3), (198.5, 107.3), (202.7, 107.3),
                        (206.8, 107.3)],
        "mouth_lower": [(190.2, 107.3), (194.3, 110.6), (198.5, 112), (202.7, 110.6),
                        (206.8, 107.3)],
        "jaw": [(173.5, 100), (175, 108), (178, 114), (182, 119.5), (187.5, 124),
                (193.5, 127), (198.5, 127.8), (203.5, 127), (209.5, 124), (215, 119.5),
                (219, 114), (222, 108), (223.5, 100)],
    },
}


# The first row of the head must reach at least this many pixels right of the middle.
MIN_HALF_WIDTH = 4


def row_extent(is_inside, y, x_from, x_to, run=2):
    """Leftmost and rightmost x in row y where is_inside(x, y) is true for `run` pixels
    in a row. Shorter runs (a noisy pixel, a thin vertical line) are ignored.
    Returns None when the row has no such pixels.
    """
    xs = [x for x in range(x_from, x_to - run + 1)
          if all(is_inside(x + i, y) for i in range(run))]
    if not xs:
        return None
    return xs[0], xs[-1] + run


def smooth(values, reach=2):
    """Moving average: every value becomes the average of itself and its neighbours."""
    result = []
    for i in range(len(values)):
        part = values[max(0, i - reach):i + reach + 1]
        result.append(sum(part) / len(part))
    return result


def outline_polygon(px, profile):
    """The person's outline: left edge from top to bottom, then right edge back up.

    Symmetric: only the right edge is measured, the left one is its mirror image.
    """
    left, top, right, bottom = profile["frame"]
    border = profile["border"]
    axis = (left + right) / 2

    def is_person(x, y):
        return profile["is_person"](px, x, y)

    skip = profile["skip_rows"](px) if "skip_rows" in profile else set()
    rows = []
    for y in range(top + border, bottom - border):
        if y in skip:
            continue
        extent = row_extent(is_person, y, left + border, right - border, run=3)
        if extent:
            edge = extent[1]
            # The person touches the frame line: extend to the real photo edge.
            if edge >= right - border - 1:
                edge = right
            rows.append((y, edge))

    # Narrow rows at the very top are not the head yet, but a thin vertical line
    # above it (e.g. the dashed middle line in the US drawing): leave them out.
    while rows and rows[0][1] - axis < MIN_HALF_WIDTH:
        rows.pop(0)

    ys = [y for y, _ in rows]
    rights = smooth([edge for _, edge in rows])
    lefts = [2 * axis - edge for edge in rights]
    # The bottom rows touch the frame too: the outline goes down to the photo edge.
    ys[-1] = bottom

    # Every 3rd row is enough for a smooth line (fewer points, smaller file).
    step = 3
    left_side = [(lefts[i], ys[i]) for i in range(0, len(ys), step)]
    right_side = [(rights[i], ys[i]) for i in range(0, len(ys), step)]
    # Close the top with the middle of the first row, so the head is round, not flat.
    head_top = (axis, ys[0])
    return ([head_top] + left_side + [(lefts[-1], bottom), (rights[-1], bottom)]
            + right_side[::-1])


def eye_center(px, guess_x, guess_y, dark=90):
    """The center of the dark iris pixels around the guessed spot."""
    points = [(x, y) for x in range(guess_x - 6, guess_x + 7)
              for y in range(guess_y - 5, guess_y + 6)
              if brightness(px[x, y]) < dark]
    return (sum(x for x, _ in points) / len(points) + 0.5,
            sum(y for _, y in points) / len(points) + 0.5)


def mirror_path(points, axis):
    """Make a path going from left to right symmetric: keep the part right of the
    axis and mirror it to the left.

    Where the path crosses the axis, a point is added exactly on it,
    so the mirrored line joins the original one without a gap.
    """
    right_part = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if x1 < axis <= x2:
            # linear interpolation: how far along the segment the axis is (0-1)
            t = (axis - x1) / (x2 - x1)
            right_part.append((axis, y1 + t * (y2 - y1)))
    right_part += [(x, y) for x, y in points if x > axis]
    mirrored = [(2 * axis - x, y) for x, y in reversed(right_part)]
    if mirrored and right_part[0][0] == axis:
        mirrored.pop()  # the point on the axis would be there twice
    return mirrored + right_part


def mirror_closed_shape(upper, lower, axis):
    """A symmetric closed shape from its upper and lower edges (both left to right)."""
    upper = mirror_path(upper, axis)
    lower = mirror_path(lower, axis)
    # The corners are in both edges: leave them out of the lower one.
    return upper + lower[1:-1][::-1]


def to_fractions(points, frame):
    """Image pixels -> fractions of the photo frame, rounded to 4 decimal places."""
    left, top, right, bottom = frame
    return [[round((x - left) / (right - left), 4), round((y - top) / (bottom - top), 4)]
            for x, y in points]


def make_template(name, image_path):
    profile = PROFILES[name]
    image = Image.open(image_path).convert("RGB")
    px = image.load()
    frame = profile["frame"]
    axis = (frame[0] + frame[2]) / 2  # the vertical middle line of the photo

    outline = outline_polygon(px, profile)
    # Symmetry: the left eye is the right eye mirrored.
    if "right_eye" in profile:
        right_eye = profile["right_eye"]
    else:
        right_eye = eye_center(px, *profile["right_eye_guess"])
    eyes = [(2 * axis - right_eye[0], right_eye[1]), right_eye]
    nose = mirror_path(profile["nose"], axis)
    jaw = mirror_path(profile["jaw"], axis)
    mouth = mirror_closed_shape(profile["mouth_upper"], profile["mouth_lower"], axis)

    def fy(y):
        return round((y - frame[1]) / (frame[3] - frame[1]), 4)

    template = {"name": name, "description": profile["description"]}
    for key in ("document_mm", "document_in"):
        if key in profile:
            template[key] = profile[key]
    template.update({
        "source": dict(profile["source"], size_px=list(image.size),
                       photo_frame_px=list(frame), traced=str(date.today())),
        # Anchor points for automatic fitting later, as fractions of the photo.
        "anchors": {
            "head_top_y": fy(min(y for _, y in outline)),
            "chin_y": fy(max(y for _, y in jaw)),
            "eye_line_y": fy(right_eye[1]),
            "face_center_x": 0.5,
        },
        # closed shapes: outline, mouth; open lines: nose, jaw; points: eyes
        "outline": to_fractions(outline, frame),
        "eyes": to_fractions(eyes, frame),
        "nose": to_fractions(nose, frame),
        "mouth": to_fractions(mouth, frame),
        "jaw": to_fractions(jaw, frame),
    })
    return template


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in PROFILES:
        sys.exit(f"Usage: python tools/trace_template.py <{'|'.join(PROFILES)}> image")
    name = sys.argv[1]
    template = make_template(name, sys.argv[2])
    output = TEMPLATES_DIR / f"{name}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "w", encoding="utf-8") as f:
        json.dump(template, f, indent=1)
        f.write("\n")
    print(f"Saved {output}: outline {len(template['outline'])} points, "
          f"anchors {template['anchors']}")


if __name__ == "__main__":
    main()
