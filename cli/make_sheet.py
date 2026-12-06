"""Create a print sheet with multiple copies of ID photos (one or more people).

Examples:
    python cli/make_sheet.py photo.jpg --document 35x45 --paper 10x15 --gap 2 --cut-lines
    python cli/make_sheet.py anna.jpg jan.jpg                   # two people on one sheet
    python cli/make_sheet.py photo.jpg --unit in --gap 0.1     # inches for this run only
    python cli/make_sheet.py photo.jpg --crop-y top             # crop a too tall photo from the top
    python cli/make_sheet.py --unit in --crop-y top --save      # save these as defaults in config.json
    python cli/make_sheet.py photo.jpg --template pl-id-35x45 --auto-fit   # crop by the eyes
    python cli/make_sheet.py --list                             # available documents and papers
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

# The script lives in cli/ and the modules in core/. We add the project directory
# to the list of places Python searches for modules, so "from core ..." works.
PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

from PIL import Image, ImageDraw, ImageOps  # noqa: E402  (import after changing sys.path)

from core import (autofit, config, crop, eyes, formats, layout, quality,  # noqa: E402
                  templates, units)

CUT_LINE_COLOR = (180, 180, 180)  # light grey

# Where sheets go when --output is not given.
OUTPUT_DIR = PROJECT_DIR / "output"

# JPEG always compresses a little; 100 is the highest quality (least loss).
# subsampling=0 keeps full colour detail. For truly lossless output use .png or .tif.
JPEG_QUALITY = 100

# Options that can also be stored in config.json: option name -> config key.
# Their command-line default is None, meaning "not given, use config.json".
SAVABLE_OPTIONS = {
    "unit": "unit",
    "crop_x": "crop_x",
    "crop_y": "crop_y",
    "align": "align",
    "scale_to": "scale_to",
    "min_dpi": "min_dpi",
}


def parse_args():
    """Describe the available options and read them from the command line."""
    parser = argparse.ArgumentParser(
        description="Print sheet with copies of ID photos (one or more people).",
        epilog="Support the project: https://paypal.me/RafalRudowski")
    # nargs="*" means: any number of files (also none, for --list or --save).
    parser.add_argument("photos", nargs="*",
                        help="photo file(s), one per person; the first photo gets "
                             "the extra copies when they do not divide evenly")
    parser.add_argument("--document", default="35x45",
                        help="format from the list (--list) or custom, e.g. 30x40 (default: 35x45)")
    parser.add_argument("--template", choices=formats.DOCUMENT_TEMPLATES,
                        help="official guidelines with a head outline; sets --document "
                             "(see --list)")
    parser.add_argument("--auto-fit", action="store_true",
                        help="find the eyes and crop so they are where the template has them "
                             "(needs --template)")
    parser.add_argument("--paper", default="10x15",
                        help="paper from the list (--list) or custom, e.g. 100x150 (default: 10x15)")
    parser.add_argument("--dpi", type=int, default=300,
                        help="print resolution (default: 300)")
    parser.add_argument("--gap", type=float, default=0.0,
                        help="gap between photos in the current unit (default: 0)")
    parser.add_argument("--margin", type=float, default=0.0,
                        help="margin from the paper edges in the current unit (default: 0)")
    parser.add_argument("--orientation", choices=layout.ORIENTATIONS, default="auto",
                        help="paper orientation (default: auto, more copies wins)")
    parser.add_argument("--align", choices=layout.ALIGNMENTS,
                        help="where to place the photos: corner, center, center-x, center-y, "
                             "or auto = corner without gap and cut lines, else center "
                             "(default: from config.json, else auto)")
    parser.add_argument("--cut-lines", action="store_true",
                        help="draw thin cut lines")
    parser.add_argument("-o", "--output",
                        help="output file (default: output/<photo name>_<date-time>.jpg "
                             "in the project directory)")
    parser.add_argument("--unit", choices=units.UNITS,
                        help="unit of measurement (default: from config.json, else mm)")
    parser.add_argument("--crop-x", choices=crop.CROP_X,
                        help="where to crop a photo that is too wide "
                             "(default: from config.json, else center)")
    parser.add_argument("--crop-y", choices=crop.CROP_Y,
                        help="where to crop a photo that is too tall "
                             "(default: from config.json, else center)")
    parser.add_argument("--scale-to", choices=quality.SCALE_MODES,
                        help="make several photos the same pixel size: smallest, largest or none "
                             "(default: from config.json, else smallest)")
    parser.add_argument("--min-dpi", type=int,
                        help="reject photos with a lower resolution at the document size, "
                             "0 = no check (default: from config.json, else 300)")
    parser.add_argument("--save", action="store_true",
                        help="save the given --unit / --crop-x / --crop-y / --align / "
                             "--scale-to / --min-dpi in config.json as defaults")
    parser.add_argument("--list", action="store_true",
                        help="show available documents and papers")
    return parser.parse_args()


def print_formats():
    print("Documents (--document):")
    for name, doc in formats.DOCUMENTS.items():
        print(f"  {name:10} {doc.size}  - {doc.description}")
    print("Templates (--template, with --auto-fit to crop by the eyes):")
    for name, template in formats.DOCUMENT_TEMPLATES.items():
        print(f"  {name:12} {template.label}  (document {template.document})")
    print("Papers (--paper):")
    for name, size in formats.PAPERS.items():
        print(f"  {name:10} {size}")
    print("You can also give a custom size, e.g. --paper 100x150 (in the current unit).")


def load_photo(path):
    """Load the photo and rotate it according to the EXIF orientation."""
    image = Image.open(path)
    # Cameras/phones often store rotation only in EXIF metadata.
    # exif_transpose actually rotates the pixels, so the photo is not sideways.
    image = ImageOps.exif_transpose(image)
    return image.convert("RGB")  # RGB: no transparency, compatible with JPEG


def fix_proportions(image, name, doc_w_mm, doc_h_mm, crop_x, crop_y):
    """Crop the photo to the document's proportions (pixels are only removed)."""
    box = crop.crop_box(image.width, image.height, doc_w_mm, doc_h_mm, crop_x, crop_y)
    if box == (0, 0, image.width, image.height):
        return image  # proportions already match

    left, top, right, bottom = box
    removed = {
        "left": left,
        "right": image.width - right,
        "top": top,
        "bottom": image.height - bottom,
    }
    # Build a text like "2 px left, 2 px right", skipping sides with 0 px.
    removed_text = ", ".join(f"{px} px {side}" for side, px in removed.items() if px)

    cropped = image.crop(box)
    print(f"Cropped:    {name}: {image.width}x{image.height} -> "
          f"{cropped.width}x{cropped.height} px to match the document ({removed_text})")
    return cropped


def auto_crop(image, name, template, doc_w_mm, doc_h_mm):
    """Crop the photo so the eyes and the mouth are where the template has them.

    The eye distance and the eye-to-mouth distance set the frame size, the point
    between the eyes its position. Returns the cropped photo, or None without a face.
    """
    ratio = doc_w_mm / doc_h_mm
    # The eyes are looked for on a small copy (pure Python is slow on big photos).
    scale = min(1.0, eyes.WORK_SIZE / max(image.size))
    small = image.convert("L")
    if scale < 1:
        small = small.resize((round(image.width * scale), round(image.height * scale)),
                             Image.Resampling.BOX)
    found = eyes.find_eyes(list(small.get_flattened_data()), small.width, small.height,
                           mouth_distance=autofit.mouth_distance(template, ratio))
    if found is None:
        return None
    left_eye = (found.left[0] / scale, found.left[1] / scale)
    right_eye = (found.right[0] / scale, found.right[1] / scale)
    mouth_y = found.mouth / scale if found.mouth is not None else None
    fit = autofit.fit_to_face(left_eye, right_eye, mouth_y, template,
                              ratio, image.width, image.height)
    used_mouth = fit.used_mouth
    score = autofit.fit_score(found.found,
                              autofit.mouth_mismatch(left_eye, right_eye, mouth_y,
                                                     template, ratio),
                              fit.smaller, fit.shift, autofit.tilt(left_eye, right_eye))
    left, top, width, height = crop.box_to_pixels(fit.box, image.width, image.height)
    how = {2: "both eyes found", 1: "one eye found, the other guessed",
           0: "eyes guessed from the face"}[found.found]
    if used_mouth:
        how += ", mouth found"
    elif mouth_y is not None:
        how += ", the mouth did not match the eyes (not used)"
    else:
        how += ", mouth not found (eyes only)"
    print(f"Auto-fit:   {name}: {how}, eye distance {found.distance / scale:.0f} px, "
          f"crop {width}x{height} px at ({left}, {top}), score {score:g}/5")
    if fit.smaller > autofit.MAX_SMALLER:
        print(f"Warning:    {name}: the face is too big for this photo and document: the "
              f"frame had to be {fit.smaller:.0%} smaller, so the eyes are not in their place")
    elif not fit.exact:
        print(f"Warning:    {name}: the face is too close to the photo's edge, so the frame "
              f"was moved by {fit.shift:.0%} of its height")
    return image.crop((left, top, left + width, top + height))


def default_output_path(photo_paths, now=None, output_dir=OUTPUT_DIR):
    """Build the default output path, e.g. output/photo_20261106-1432.jpg.

    With several photos the names are joined: output/anna+jan_20261106-1432.jpg.
    The sheet is always saved as JPEG, even if the input was e.g. PNG.
    If a file with that name already exists (two runs in the same minute),
    a number is added: photo_20261106-1432-2.jpg, -3.jpg, ...
    """
    now = now or datetime.now()
    # .stem is the file name without directory and extension: "scans/anna.png" -> "anna"
    stem = "+".join(Path(path).stem for path in photo_paths)
    base = f"{stem}_{now:%Y%m%d-%H%M}"  # %Y year, %m month, %d day, %H hour, %M minute
    path = output_dir / f"{base}.jpg"
    number = 2
    while path.exists():
        path = output_dir / f"{base}-{number}.jpg"
        number += 1
    return path


def build_sheet(photos, owners, sheet_layout, dpi, cut_lines):
    """Create the sheet image (Pillow) from the calculated layout.

    photos - list of images, one per person
    owners - for each place on the sheet, the number of the person (see assign_people)
    """
    sheet_w = units.mm_to_px(sheet_layout.paper_width, dpi)
    sheet_h = units.mm_to_px(sheet_layout.paper_height, dpi)
    photo_w = units.mm_to_px(sheet_layout.photo_width, dpi)
    photo_h = units.mm_to_px(sheet_layout.photo_height, dpi)

    sheet = Image.new("RGB", (sheet_w, sheet_h), "white")

    # Lines are drawn BEFORE the photos: anything under a photo gets covered.
    if cut_lines:
        draw = ImageDraw.Draw(sheet)
        xs, ys = layout.cut_lines_px(sheet_layout, dpi)
        for x in xs:
            draw.line([(x, 0), (x, sheet_h - 1)], fill=CUT_LINE_COLOR, width=1)
        for y in ys:
            draw.line([(0, y), (sheet_w - 1, y)], fill=CUT_LINE_COLOR, width=1)

    # Scale each photo once, then paste copies at the calculated positions.
    # LANCZOS is a resampling method that gives a sharp, good-quality result.
    scaled = [photo.resize((photo_w, photo_h), Image.Resampling.LANCZOS) for photo in photos]
    # zip() walks through two lists side by side: (position 1, owner 1), (position 2, owner 2)...
    for (x, y), owner in zip(layout.positions_px(sheet_layout, dpi), owners):
        sheet.paste(scaled[owner], (x, y))
    return sheet


def main():
    # perf_counter() is a precise clock for measuring how long something takes.
    # Only the difference between two readings matters, not the value itself.
    start_time = time.perf_counter()
    args = parse_args()

    # 1. Settings: a command-line option wins over config.json, which wins over defaults.
    try:
        settings = config.load_config()
    except ValueError as error:
        sys.exit(f"Error in {config.CONFIG_PATH}: {error}")

    # vars(args) turns the options into a dictionary, e.g. {"unit": "in", "crop_x": None, ...}
    given = {key: vars(args)[option] for option, key in SAVABLE_OPTIONS.items()
             if vars(args)[option] is not None}
    settings.update(given)

    if args.save:
        if not given:
            sys.exit("Nothing to save: add e.g. --unit or --min-dpi together with --save")
        config.save_settings(given)
        print(f"Saved to {config.CONFIG_PATH}: {given}")

    if args.list:
        print_formats()
        return
    if not args.photos:
        if args.save:
            return  # only saving settings, no sheet to generate
        sys.exit("Please give a photo file. Help: python cli/make_sheet.py --help")

    unit = settings["unit"]

    template = None
    if args.template:
        # The template decides the document size (its outline only fits that size).
        args.document = formats.DOCUMENT_TEMPLATES[args.template].document
        template = templates.load_template(args.template)
    elif args.auto_fit:
        sys.exit("Error: --auto-fit needs a template, e.g. --template pl-id-35x45 (see --list)")

    # 2. Convert all dimensions to millimetres.
    try:
        document = formats.find_document(args.document, unit)
        paper = formats.find_paper(args.paper, unit)
        gap_mm = units.to_mm(args.gap, unit)
        margin_mm = units.to_mm(args.margin, unit)
        if args.dpi <= 0:
            raise ValueError("DPI must be greater than zero")

        # 3. Calculate the layout (pure math from core/layout.py).
        align = layout.resolve_align(settings["align"], gap_mm, args.cut_lines)
        sheet_layout = layout.compute_layout(
            paper.width_mm, paper.height_mm,
            document.size.width_mm, document.size.height_mm,
            gap=gap_mm, margin=margin_mm, orientation=args.orientation, align=align,
        )

        # Which person goes where (the first photo gets the extra copies).
        owners = layout.assign_people(sheet_layout.columns, sheet_layout.rows,
                                      len(args.photos))
    except ValueError as error:
        sys.exit(f"Error: {error}")

    doc_w, doc_h = sheet_layout.photo_width, sheet_layout.photo_height

    # 4. Load each photo and crop it to the document's proportions.
    photos = []
    for path in args.photos:
        try:
            photo = load_photo(path)
        except OSError as error:
            sys.exit(f"Cannot open the photo: {error}")
        if args.auto_fit:
            fitted = auto_crop(photo, Path(path).name, template, doc_w, doc_h)
            if fitted is None:
                print(f"Warning:    {Path(path).name}: no face found, cropping as usual")
            else:
                photo = fitted
        # Crop to the document's proportions. After auto-fit this only removes
        # a pixel left over from rounding, if any.
        photos.append(fix_proportions(photo, Path(path).name, doc_w, doc_h,
                                      settings["crop_x"], settings["crop_y"]))

    # 5. Check the resolution. All bad photos are listed at once, not only the first.
    too_low = []
    for path, photo in zip(args.photos, photos):
        dpi = quality.effective_dpi(photo.width, photo.height, doc_w, doc_h)
        print(f"Photo:      {Path(path).name}: {photo.width}x{photo.height} px, {dpi:.0f} DPI")
        if dpi < settings["min_dpi"]:
            too_low.append(f"{Path(path).name} ({dpi:.0f} DPI)")
    if too_low:
        sys.exit(f"Error: resolution too low, minimum is {settings['min_dpi']} DPI: "
                 f"{', '.join(too_low)}. Use a better scan, or lower the limit with --min-dpi.")

    # 6. Make all photos the same pixel size (by default: like the smallest one).
    if len(photos) > 1:
        target = quality.common_size([photo.size for photo in photos], settings["scale_to"])
        if target is not None:
            for i, photo in enumerate(photos):  # enumerate gives (index, item)
                if photo.size != target:
                    print(f"Scaled:     {Path(args.photos[i]).name}: "
                          f"{photo.width}x{photo.height} -> {target[0]}x{target[1]} px "
                          f"({settings['scale_to']})")
                    photos[i] = photo.resize(target, Image.Resampling.LANCZOS)

    # 7. Build the sheet and save it.
    sheet = build_sheet(photos, owners, sheet_layout, args.dpi, args.cut_lines)

    if args.output:
        output = Path(args.output)
    else:
        OUTPUT_DIR.mkdir(exist_ok=True)  # create output/ if it does not exist yet
        output = default_output_path(args.photos)

    # dpi=(...) stores the resolution in the metadata, so the printing program
    # knows the physical size of the image.
    save_options = {"dpi": (args.dpi, args.dpi)}
    if output.suffix.lower() in (".jpg", ".jpeg"):
        save_options.update(quality=JPEG_QUALITY, subsampling=0)
    try:
        sheet.save(output, **save_options)
    except (OSError, ValueError) as error:  # e.g. missing directory or unknown extension
        sys.exit(f"Cannot save {output}: {error}")

    # 8. Summary.
    def show(mm):
        return f"{units.from_mm(mm, unit):g} {unit}"

    print(f"Document:   {document.description}")
    print(f"Paper:      {paper} ({sheet_layout.orientation}), "
          f"{sheet.width}x{sheet.height} px at {args.dpi} DPI")
    print(f"Gap:        {show(gap_mm)}, margin: {show(margin_mm)}, align: {align}")
    print(f"Copies:     {sheet_layout.count} "
          f"(columns: {sheet_layout.columns}, rows: {sheet_layout.rows})")
    if len(args.photos) > 1:
        # owners.count(i) counts how many places belong to person i.
        per_person = ", ".join(f"{Path(path).name}: {owners.count(i)}"
                               for i, path in enumerate(args.photos))
        print(f"Per person: {per_person}")
    print(f"Saved:      {output}")
    # perf_counter() returns seconds, multiply by 1000 to get milliseconds.
    elapsed_ms = (time.perf_counter() - start_time) * 1000
    print(f"Time:       {elapsed_ms:.1f} ms")


# This condition is true only when the file is run directly
# (not when it is imported from another file).
if __name__ == "__main__":
    main()
