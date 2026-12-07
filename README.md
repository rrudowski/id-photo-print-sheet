# ID Photo Print Sheet – GIMP 3 Plugin & Python CLI

Turns a photo into a print-ready sheet, e.g. 10x15 cm or 4x6 in, filled with as many
copies of an ID / passport / visa photo as fit. Works as a **GIMP 3 plug-in** (with a
crop preview, head outline templates and automatic fitting to the face) and as a
**Python command-line tool**.

## GIMP 3 plug-in

[![The plug-in's dialog](docs/images/id-photo-print-sheet-gimp-plugin-small.jpg)](docs/images/id-photo-print-sheet-gimp-plugin.jpg)

Menu: **Filters > Documents > Print Sheet...** (Polish GIMP: Filtry > Dokumenty >
Arkusz do druku...). It takes the open image, crops it to the frame chosen in the
preview and opens a new image with the sheet. The dialog is in English or Polish,
following GIMP's language; the "About this plug-in" button shows what it is for and
the disclaimer.

### Installation

You need only **GIMP 3** (it already contains Python). Download
`id-photo-print-sheet-gimp-<version>.zip` from
[Releases](https://github.com/rrudowski/id-photo-print-sheet/releases) and unzip it into GIMP's plug-ins folder
(**Edit > Preferences > Folders > Plug-ins**), then restart GIMP. Step by step for
Windows, macOS and Linux: the plug-in's guide,
[`gimp-plugin/id-photo-print-sheet/README.md`](gimp-plugin/id-photo-print-sheet/README.md).

From this project: `./dev.sh gimp-install` installs it on this computer (for
development), `./dev.sh gimp-package` makes `dist/id-photo-print-sheet-gimp-<version>.zip`
with everything the plug-in needs (also `core/`, the templates and the models).
The version is `VERSION` in `gimp-plugin/id-photo-print-sheet/id-photo-print-sheet.py`.

### How it works

The dialog shows a preview of the image with a frame that always has the document's
proportions. At the start it is the biggest frame that fits, centered. Drag it to move it,
drag a corner or use the mouse wheel to resize it, double click to reset it.
Choosing another document changes the frame's proportions.
Below the preview the frame's size in pixels and its resolution (DPI) at the document
size are shown while you move it. When it is below "Minimum photo DPI", the text and
the frame turn red (the sheet would not be made).
**Fit to the eyes** under the preview (with a template) does the same as `--auto-fit`:
it puts the frame so the eyes and the mouth are where the template has them.
Under the button it always shows **Fit result: x/5**, 1-5 in half steps
(`autofit.fit_score`). It judges the result: a frame that cannot be put where the
template wants it (the face too big for the photo, so the frame had to be over 3%
smaller, or moved over 10% of its height at the photo's edge) costs 2.5; moved
3-10% -0.5; one eye guessed -1, both -1.5; no usable mouth -1, eyes and mouth
disagree by 10-20% -0.5; head tilted over 5° -0.5. With no face it shows 0/5 and the reason.
The details behind it (what was
found, eye distance, tilt) are shown only in developer mode: `DEBUG` in the plug-in
file, or start GIMP with `ID_PHOTO_DEBUG=1 gimp`. Scripts can set the
`auto-fit` argument instead.
**Saved settings** at the top right replace GIMP's own "Save Settings" / "Load Saved
Settings" buttons: named presets with a suggested name (template, document, paper),
a list to load or delete them (`core/presets.py`, stored in
`~/.config/GIMP/3.2/plug-in-settings/id-photo-print-sheet-presets.json`).
Under the settings a small **Sheet preview** (at most 350x300 px) shows the whole sheet
with all copies of the cropped photo and the cut lines; it is redrawn after every
change of a setting or of the frame (`sheet_preview.py`, the layout comes from
`core/layout.py`, like the real sheet).

The **Template** list (above Document) has official guidelines, e.g.
**PL ID card / passport (35x45 mm)**. A template sets the document size and shows the
outline from the official example photo in the frame instead of the thirds lines:
the photo is slightly darker outside the outline, and the outline, the eye centers,
the nose, the mouth and the jaw line are drawn in white. Move and resize the frame
until the person's face matches them. Choosing another document size by hand
switches the template to "Custom (no outline)". The templates are listed in
`DOCUMENT_TEMPLATES` in `core/formats.py`; the Document list has each size only once.

## Command line (Python)

### Installation

```bash
python3 -m venv .venv              # or: python3 -m virtualenv .venv
source .venv/bin/activate          # activates the environment ("(.venv)" appears in the prompt)
pip install -r requirements.txt
```

### Examples

Test photos for trying out the commands are in the `examples/` directory
(1024x1311 px each). Run the commands below from the project directory, with `.venv` activated.

- `examples/input-1.jpg` - person 1
- `examples/input-2.jpg` - person 2
- `examples/input-3.jpg` - person 3

The people in these photos are fictional: the images were generated with AI
and the faces are pixelated. They do not show real persons.

Any photo size works, the proportions are fixed automatically. The photos are slightly too wide for 35x45 mm, so each one is cropped first:

```
Cropped:    input-1.jpg: 1024x1311 -> 1020x1311 px to match the document (2 px left, 2 px right)
```

#### One person, no gap, no cut lines

The copies form one solid block in the top-left corner, so only 2 cuts are needed.

```bash
python cli/make_sheet.py examples/input-1.jpg
```

![One person in the corner](docs/images/output-1-single.jpg)

#### One person, gap and cut lines

```bash
python cli/make_sheet.py examples/input-1.jpg --gap 2 --cut-lines
```

![One person with gap and cut lines](docs/images/output-2-gap-cut-lines.jpg)

#### Three people, cut lines, no margin

8 places for 3 people do not divide evenly, so the first photos get the extra copies:
3, 3 and 2, filled column by column from the left.

```bash
python cli/make_sheet.py examples/input-1.jpg examples/input-2.jpg examples/input-3.jpg --cut-lines --align corner
```

![Three people with cut lines](docs/images/output-3-three-people.jpg)

All examples: 10x15 cm paper, 300 DPI, 1772x1181 px. Without `-o` the result goes to
`output/<photo name>_<date-time>.jpg`.

### Usage

```bash
# 10x15 sheet with 35x45 mm copies, 2 mm gap, cut lines
python cli/make_sheet.py photo.jpg --document 35x45 --paper 10x15 --dpi 300 --gap 2 --cut-lines

# without -o the sheet goes to output/<photo name>_<YYYYMMDD-HHMM>.jpg

# custom output file
python cli/make_sheet.py photo.jpg -o my_sheet.jpg

# 3 mm margin from the paper edges, forced portrait orientation
python cli/make_sheet.py photo.jpg --margin 3 --orientation portrait

# list available documents and papers
python cli/make_sheet.py --list
```

### Automatic crop by the eyes

```bash
python cli/make_sheet.py photo.jpg --template pl-id-35x45 --auto-fit --cut-lines
```

`--template` chooses official guidelines (it also sets the document, see `--list`).
`--auto-fit` finds the face, the eyes and the mouth and crops so they are where the
template has them: the **eye distance and the eye-to-mouth distance set the crop size**
(their average; when they differ by more than 20% the mouth is ignored), the point
between the eyes and the eye and lip lines its position. It is approximate (front-facing photos, open eyes) and takes a few seconds.
When an eye is not found it is guessed (mirrored, or from the face); without a face
the photo is cropped as usual. Detection is pure Python (`core/haar.py`,
`core/eyes.py`) with OpenCV's trained Haar cascades in `models/`, so it also works
inside GIMP, which has no OpenCV; the crop math is in `core/autofit.py`.

### Several people on one sheet

Give one photo per person. The sheet is filled with as many copies as fit, column by
column from left to right, so each person's copies lie next to each other. If the places
do not divide evenly, the first photos get one copy more (e.g. 8 places, 3 people -> 3, 3, 2).
All people use the same document format.

```bash
python cli/make_sheet.py anna.jpg jan.jpg ola.jpg
```

Photos may have different pixel sizes. After cropping to the document's proportions
they are made the same size with `--scale-to`:

- `smallest` (default) - bigger photos are scaled down to the smallest one, so all
  copies have the same sharpness
- `largest` - smaller photos are scaled up to the largest one
- `none` - every photo keeps its own size

### Minimum resolution

Each photo (after cropping) must have at least `--min-dpi` pixels per inch at the
document size, otherwise the program stops with an error. Default: 300 DPI, which for
35x45 mm means at least about 413x531 px. `--min-dpi 0` turns the check off.

### Photo proportions

If the photo's proportions do not match the document, it is cropped automatically
(pixels are only removed, never added). Only the dimension that is too large is cropped:

- `--crop-x center|left|right` - for a photo that is too wide (default: `center`)
- `--crop-y center|top|bottom` - for a photo that is too tall (default: `center`)

With `center` and an odd number of pixels, the extra pixel is taken from the left
(width) or from the bottom (height).

### Placement on the paper

`--align` decides where the block of photos goes:

- `auto` (default) - `corner` when there is no gap and no cut lines, otherwise `center`
- `corner` - top-left corner: the photos form one solid block that needs only 2 cuts
  to separate from the paper
- `center` - centered on both axes
- `center-x` - centered horizontally, at the top
- `center-y` - centered vertically, at the left

`--margin` is respected in every mode (in `corner` mode the block starts at the margin).

### Units (mm / inches)

`--gap`, `--margin` and custom sizes (e.g. `--paper 4x6`) are given in the current unit
(`--unit mm|in`). Named formats from the list (`35x45`, `4x6in`) always have a fixed size.

### Saved defaults (config.json)

`--unit`, `--crop-x`, `--crop-y`, `--align`, `--scale-to` and `--min-dpi` apply to a single run. Add `--save` to store them
in `config.json` as the new defaults (you can also edit the file by hand):

```bash
python cli/make_sheet.py photo.jpg --unit in --gap 0.1    # inches for this run only
python cli/make_sheet.py --unit in --crop-y top --save     # save as defaults
python cli/make_sheet.py --unit mm --save                  # back to mm
```

Priority: command-line option > `config.json` > built-in default.

Sheets are saved as JPEG at the highest quality (100). For a lossless file give
a `.png` or `.tif` name with `-o`.

Print at **100% scale** (no "fit to page"), so the photos have the exact size.

## Head outline templates

| Template | Document | Traced from |
|---|---|---|
| `templates/pl-id-35x45.json` | 35x45 mm (PL ID card / passport) | gov.pl example photo: https://www.gov.pl/photo/9d4ab9ae-dc84-495d-a1e7-16772d26c8b0 |
| `templates/us-2x2in.json` | 2x2 in (US passport) | travel.state.gov photo composition template (2013 archive): https://webarchive.library.unt.edu/web/20130213211201im_/http://www.travel.state.gov/images/photo_reqs/dimensions-inch.gif |

Both were downloaded on 2026-12-02. The outline is found automatically, the eyes
(PL: automatically, US: by hand), nose, mouth and jaw line were measured by hand.
Templates are symmetric: the right half was mirrored onto the left half.
All points are fractions of the photo (0-1).
The source images are not stored here; to make a template again, download its image
and run:

```bash
python tools/trace_template.py pl-id-35x45 example.jpg
python tools/trace_template.py us-2x2in dimensions-inch.gif
```

A template only shows how the official example looks. It does not check the
official requirements (e.g. the allowed head size); verify those on the official pages.

## Disclaimer

The result is exactly what you see in the preview and in the generated sheet.
There is no guarantee that the proportions, the scale or the size of the printed
photos are correct, nor that an office will accept the photo for a document.
Always check the official requirements and measure the print.

## License

GNU General Public License, version 3 or later (GPL-3.0-or-later), see `LICENSE`.
Except `models/*.xml`: OpenCV's Haar cascades under the Intel License Agreement
(BSD-style, GPL-compatible), see `models/README.md`.

## Support

If this tool saved you time, you can buy me a coffee ☕ [PayPal](https://paypal.me/RafalRudowski), feel free to mention *id-photo-print-sheet* in the note

## Tests

```bash
./dev.sh test        # no need to activate .venv first
./dev.sh test -v     # extra options are passed on to pytest
```

Or, with `.venv` activated, simply `pytest`.

## Structure

```
core/units.py      units, mm <-> inch <-> pixel conversion
core/formats.py    document and paper formats (data)
core/layout.py     sheet geometry (pure math, no Pillow/GIMP)
core/crop.py       cropping to the document's proportions
core/quality.py    resolution check, matching photo sizes
core/config.py     saved settings (config.json)
core/templates.py  head outline templates (reading, checking)
core/presets.py    named presets of the GIMP plug-in (saving, loading, suggested name)
core/haar.py       face / eye detection with Haar cascades (pure Python)
core/eyes.py       eye centers and the mouth on a portrait (face, eyes, pupils, guesses)
core/autofit.py    crop frame from the eyes, the mouth and a template
models/            OpenCV Haar cascades (face, eye) with their license
cli/make_sheet.py  command-line script (Pillow)
gimp-plugin/       GIMP 3 plug-in (GIMP API, no Pillow) and its crop preview (GTK)
templates/         head outline templates (JSON)
tools/             helper scripts, e.g. trace_template.py
tests/             pytest tests
dev.sh             development tasks (./dev.sh help), e.g. gimp-install, gimp-package
dist/              built plug-in zips (not in git)
LICENSE            GNU GPL version 3
examples/          test photos for trying out the commands
docs/images/       images used in this README
```

## Roadmap

Command line (CLI):

- [x] Stage CLI-1: sheet with copies, automatic crop to the document's proportions
- [x] Stage CLI-2: multiple people on one sheet
- [x] Stage CLI-3: automatic crop fitting (`--auto-fit`, by the eyes, approximate)

GIMP 3 plug-in:

- [x] Stage GIMP-1: sheet with copies
- [x] Stage GIMP-2: crop to the document's proportions (frame in the preview)
- [ ] Stage GIMP-3: multiple people on one sheet
- [x] Stage GIMP-4: head outline templates (Template list: PL 35x45 and US 2x2 in).
  Done differently from the first plan: the outline is vector points in JSON
  (not a transparent PNG) and it is drawn in the dialog's preview (not as a GIMP
  layer). The darkening outside the outline is fixed, no opacity setting.
- [x] Stage GIMP-5: automatic crop fitting ("Fit to the eyes", Haar cascades in pure
  Python instead of a neural network: GIMP's Python has no numpy/OpenCV)

