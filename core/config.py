"""Saved program settings (config.json in the project directory).

The file is plain JSON text, so it can also be opened and edited by hand, e.g.:
    {"unit": "mm", "crop_x": "center", "crop_y": "center", "align": "auto",
     "scale_to": "smallest", "min_dpi": 300}
"""

import json
from pathlib import Path

from core.crop import CROP_X, CROP_Y
from core.layout import ALIGNMENTS
from core.quality import SCALE_MODES
from core.units import UNITS

# Path(__file__) is the path to this file (core/config.py).
# .parent is the "core" directory, and .parent.parent is the project directory.
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"

DEFAULTS = {
    "unit": "mm",
    "crop_x": "center",
    "crop_y": "center",
    "align": "auto",
    "scale_to": "smallest",
    # Photos with a lower resolution (at the document size) are rejected.
    # 300 DPI is the usual print quality; 0 turns the check off.
    "min_dpi": 300,
}

# Allowed values for each setting: a tuple of choices, or a type (int = whole number >= 0).
ALLOWED = {
    "unit": tuple(UNITS),
    "crop_x": CROP_X,
    "crop_y": CROP_Y,
    "align": ALIGNMENTS,
    "scale_to": SCALE_MODES,
    "min_dpi": int,
}


def check_settings(settings):
    """Raise an error if any setting is unknown or has a wrong value."""
    for key, value in settings.items():
        if key not in ALLOWED:
            raise ValueError(f"Unknown setting '{key}' in {CONFIG_PATH.name}")
        allowed = ALLOWED[key]
        if allowed is int:
            # bool is a kind of int in Python (True == 1), so we exclude it explicitly.
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f"Setting '{key}' must be a whole number >= 0 (got '{value}')")
        elif value not in allowed:
            raise ValueError(f"Setting '{key}' must be one of: "
                             f"{', '.join(ALLOWED[key])} (got '{value}')")


def load_config(path=CONFIG_PATH):
    """Load settings. Missing values are filled in with defaults."""
    config = dict(DEFAULTS)  # a copy, so DEFAULTS is never modified
    if path.exists():
        with open(path, encoding="utf-8") as f:
            config.update(json.load(f))
    check_settings(config)  # catches mistakes made when editing the file by hand
    return config


def save_settings(changes, path=CONFIG_PATH):
    """Permanently change some settings, e.g. {"unit": "in"}. Others stay as they were."""
    check_settings(changes)
    config = load_config(path)
    config.update(changes)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return config
