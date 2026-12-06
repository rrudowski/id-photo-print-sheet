"""Head outline templates (templates/*.json), made with tools/trace_template.py.

A template describes where the head, eyes, nose and mouth are in an official
example photo. All coordinates are fractions of the photo: (0, 0) is the
top-left corner, (1, 1) the bottom-right one, so a template fits a frame of any size.

Only the standard library is used, so this works in the CLI, in GIMP and on a server.
"""

import json
from pathlib import Path

# templates/ lies next to core/: in the project and in the installed GIMP plug-in.
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

# Lists of points the plug-in draws, and whether each one is a closed shape.
SHAPES = {
    "outline": True,   # head, hair, ears, neck and shoulders
    "mouth": True,
    "nose": False,
    "jaw": False,
}


def load_template(name, folder=TEMPLATES_DIR):
    """Read a template by name, e.g. "pl-id-35x45" -> templates/pl-id-35x45.json."""
    path = Path(folder) / f"{name}.json"
    try:
        with open(path, encoding="utf-8") as f:
            template = json.load(f)
    except FileNotFoundError:
        raise ValueError(f"Template not found: {path}")
    check_template(template, path.name)
    return template


def check_template(template, name="template"):
    """Raise an error if a list of points is missing or a point lies outside the photo."""
    for key in list(SHAPES) + ["eyes"]:
        points = template.get(key)
        if not points:
            raise ValueError(f"{name}: missing '{key}'")
        for x, y in points:
            if not (0 <= x <= 1 and 0 <= y <= 1):
                raise ValueError(f"{name}: point ({x}, {y}) in '{key}' is outside the photo")


def to_box(points, box):
    """Fractions of the photo -> positions inside a box (left, top, right, bottom)."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    return [(left + x * width, top + y * height) for x, y in points]
