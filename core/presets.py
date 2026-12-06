"""Named presets: saved sets of settings, e.g. "PL 35x45 mm on 10x15".

The GIMP plug-in lets the user save the current settings under a name, pick one
from a list to load it, or delete it. Here is only the file handling and the
suggested name; no GIMP and no GTK, so it can be tested with pytest.

The presets are kept in one JSON file:
    {"PL 35x45 mm on 10x15": {"template": "pl-id-35x45", "document": "35x45", ...},
     "...": {...}}
The values are whatever the plug-in stores (strings, numbers, true/false).
"""

import json
from pathlib import Path

FILE_NAME = "id-photo-print-sheet-presets.json"


def load_presets(path):
    """All presets from the file as a dictionary {name: values}, sorted by name.

    A missing file means no presets yet. A broken file (e.g. edited by hand)
    raises ValueError with a readable message.
    """
    path = Path(path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as problem:
        raise ValueError(f"Cannot read presets from {path}: {problem}")
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise ValueError(f"Cannot read presets from {path}: unexpected content")
    return dict(sorted(data.items(), key=lambda item: item[0].lower()))


def save_presets(path, presets):
    """Write all presets to the file (it is replaced as a whole)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write to a temporary file first and then rename it: if something goes wrong
    # halfway, the old file is still complete.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(presets, indent=1, ensure_ascii=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def add_preset(path, name, values):
    """Save values under name (an existing preset with this name is replaced)."""
    name = name.strip()
    if not name:
        raise ValueError("The preset name is empty")
    presets = load_presets(path)
    presets[name] = dict(values)
    save_presets(path, presets)


def delete_preset(path, name):
    """Remove the preset called name (nothing happens if there is none)."""
    presets = load_presets(path)
    if presets.pop(name, None) is not None:
        save_presets(path, presets)


def suggest_name(template, document, paper, on="on"):
    """A name made from the settings, e.g. "PL 35x45 mm on 10x15".

    template - template file name like "pl-id-35x45", or None without a template;
               only its first part ("PL") goes into the name
    document - the document size as text, e.g. "35x45 mm"
    paper    - the paper as text, e.g. "10x15" or "100x150 mm"
    on       - the joining word, translated by the plug-in
    """
    name = f"{document} {on} {paper}"
    if template:
        name = f"{template.split('-')[0].upper()} {name}"
    return name
