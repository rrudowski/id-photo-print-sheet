#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""GIMP 3 plug-in: print sheet with copies of an ID photo.

Menu: Filters > Documents > Print Sheet...  (Polish GIMP: Filtry > Dokumenty > Arkusz do druku...)
The texts are in English or Polish, following GIMP's language (see i18n.py).

Takes the currently open image, crops it to the rectangle chosen in the dialog's
preview (it always has the document's proportions; by default the biggest one,
centered) and creates a NEW image with as many copies as fit on the paper.
The geometry comes from the same core/ modules as the CLI script.
Pixel work is done by GIMP itself (not Pillow, which GIMP's Python may not have).

Install with:  ./dev.sh gimp-install   (copies this file and core/ to GIMP)
"""

import os
import sys
from pathlib import Path

import gi
gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, GLib, GObject  # noqa: E402

# After installation core/ lies next to this file, in the same plug-in directory.
# We add that directory to the places Python searches for modules.
PLUGIN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PLUGIN_DIR))

from core import (autofit, crop, eyes, formats, layout, presets,  # noqa: E402
                  quality, templates, units)
from i18n import _, about_text  # noqa: E402  (translations: _("Paper") -> "Papier")

PROCEDURE_NAME = "plug-in-id-photo-print-sheet"
VERSION = "1.01"  # shown in the dialog and in "About this plug-in"
SUPPORT_URL = "https://paypal.me/RafalRudowski"  # only in About and the help text

# Developer mode: shows the details of "Fit to the eyes" (what was found, what was
# guessed) under the score. Off by default; turn it on here, or start GIMP with
# the environment variable ID_PHOTO_DEBUG=1.
DEBUG = os.environ.get("ID_PHOTO_DEBUG", "") not in ("", "0")
CUT_LINE_COLOR = "#b4b4b4"  # light grey, the same as in the CLI (180, 180, 180)

# The last entry of the document and paper lists: "Custom", with own width and height.
CUSTOM = "custom"

# Lists of choices for the dialog. Their order matters: the dialog returns the index.
DOCUMENT_NAMES = list(formats.DOCUMENTS) + [CUSTOM]
# Template list: "Custom" (no outline) first, then the official guidelines.
TEMPLATE_NAMES = [CUSTOM] + list(formats.DOCUMENT_TEMPLATES)
PAPER_NAMES = list(formats.PAPERS) + [CUSTOM]
UNIT_NAMES = list(units.UNITS)

# Fields shown only when "Custom" is chosen in the list (list field -> its extra fields).
CUSTOM_FIELDS = {
    "document": ("document-width", "document-height", "document-unit"),
    "paper": ("paper-width", "paper-height", "paper-unit"),
}
ORIENTATIONS = list(layout.ORIENTATIONS)
ALIGNMENTS = list(layout.ALIGNMENTS)

# The crop rectangle in image pixels. It is set with the mouse in the preview,
# so it has no fields in the dialog. Width 0 = the biggest rectangle, centered.
CROP_FIELDS = ("crop-left", "crop-top", "crop-width", "crop-height")

# Fields shown in the dialog, in this order (everything except the crop rectangle).
DIALOG_FIELDS = [
    "template", "document", "document-width", "document-height", "document-unit",
    "paper", "paper-width", "paper-height", "paper-unit",
    "dpi", "gap", "margin", "orientation", "align", "cut-lines", "min-dpi",
]

PREVIEW_SIZE = 400  # the preview fits in a square of this many screen pixels

# Saved settings store all dialog fields (not the crop rectangle, it belongs to
# one photo). "template" goes last when loading: setting the document first
# would switch the template back to "Custom".
PRESET_FIELDS = [field for field in DIALOG_FIELDS if field != "template"] + ["template"]


def presets_file():
    """The JSON file with the saved settings, in GIMP's own settings folder."""
    return Path(Gimp.directory()) / "plug-in-settings" / presets.FILE_NAME


def make_choice(names, labels=None):
    """Build a Gimp.Choice (a drop-down list in the dialog).

    Each entry has a "nick" (an internal name). GIMP only accepts simple nicks,
    so "3.5x5in" becomes "3-5x5in" and "A4" becomes "a4".
    """
    choice = Gimp.Choice.new()
    for index, name in enumerate(names):
        nick = name.lower().replace(".", "-")
        label = labels[index] if labels else name
        choice.add(nick, index, label, "")
    return choice


def nick(name):
    """The same nick as in make_choice, used for the default value."""
    return name.lower().replace(".", "-")


def error(procedure, message):
    """End the plug-in with an error: GIMP shows the message to the user."""
    return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR,
                                       GLib.Error(message))


def chosen_document(config):
    """The chosen document, a formats.DocumentFormat.

    A template decides the size (in the dialog they always match, but a script
    may set only the template); "Custom..." gives a format with the typed-in size.
    """
    template = chosen_template(config)
    if template != CUSTOM:
        return formats.DOCUMENTS[formats.DOCUMENT_TEMPLATES[template].document]
    name, document = chosen_size(config, "document", formats.DOCUMENTS)
    if name == CUSTOM:
        # A custom size is only a Size, so we wrap it like the formats from the list.
        return formats.DocumentFormat(description=f"Custom size {document}", size=document)
    return document


def document_size(config):
    """Size of the chosen document, a formats.Size."""
    return chosen_document(config).size


def sheet_layout_for(config):
    """Where the photos go on the paper (a layout.Layout), from the dialog's settings.

    Raises ValueError (with a message for the user) when no photo fits.
    """
    document = document_size(config)
    paper_name, paper = chosen_size(config, "paper", formats.PAPERS)
    gap_mm = config.get_property("gap")
    cut_lines = config.get_property("cut-lines")
    align = layout.resolve_align(ALIGNMENTS[config.get_choice_id("align")], gap_mm, cut_lines)
    return layout.compute_layout(
        paper.width_mm, paper.height_mm, document.width_mm, document.height_mm,
        gap=gap_mm, margin=config.get_property("margin"),
        orientation=ORIENTATIONS[config.get_choice_id("orientation")], align=align,
    )


def document_ratio(config):
    """Width / height of the chosen document."""
    size = document_size(config)
    return size.width_mm / size.height_mm


def resolution_text(region, config):
    """Text about the chosen rectangle's resolution and whether it is too low.

    Returns (text, too_low). The text uses Pango markup (simple HTML-like tags
    that GTK labels understand), e.g. <b>bold</b>.
    """
    width, height = region[2], region[3]
    size = document_size(config)
    dpi = quality.effective_dpi(width, height, size.width_mm, size.height_mm)
    min_dpi = config.get_property("min-dpi")
    too_low = dpi < min_dpi
    text = _("Selection: {width}x{height} px = <b>{dpi} DPI</b> at {size}").format(
        width=width, height=height, dpi=f"{dpi:.0f}", size=size)
    if too_low:
        # A red line explaining the problem; the sheet will not be made like this.
        warning = _("Below the minimum of {min_dpi} DPI:\n"
                    "make the frame bigger or lower the limit.").format(min_dpi=min_dpi)
        text += f"\n<span foreground='#d01010'><b>{warning}</b></span>"
    elif min_dpi > 0:
        ok = _("OK (minimum {min_dpi} DPI)").format(min_dpi=min_dpi)
        text += f"\n<span foreground='#2a8a2a'>{ok}</span>"
    return text, too_low


def chosen_template(config):
    """Name of the chosen template (a key of formats.DOCUMENT_TEMPLATES) or CUSTOM."""
    return TEMPLATE_NAMES[config.get_choice_id("template")]


def document_template(config):
    """The head outline of the chosen template, or None for "Custom"."""
    name = chosen_template(config)
    if name == CUSTOM:
        return None
    try:
        return templates.load_template(name)
    except ValueError as problem:
        Gimp.message(str(problem))  # shown in GIMP's error console, the dialog still works
        return None


# The steps of "Fit to the eyes" as shown on the progress bar: (number, text).
# The middle ones come from core/eyes.py.
FIT_STEPS = 6
STEP_PREPARE = (1, "Preparing the photo")
STEP_NUMBERS = {eyes.STEP_FACE: 2, eyes.STEP_EYES: 3, eyes.STEP_PUPILS: 4,
                eyes.STEP_GUESS_ONE: 4, eyes.STEP_GUESS_BOTH: 4, eyes.STEP_MOUTH: 5}
STEP_FRAME = (6, "Fitting the frame")


def find_eyes_in_image(image, progress=None, mouth_distance=None):
    """Find the eyes on the image (on a small copy, pure Python is slow).

    progress       - optional function progress(part_done 0-1, step number, step text)
    mouth_distance - see eyes.find_eyes (None = no mouth)
    Returns an eyes.EyesResult in the image's own pixels, or None without a face.
    """
    def report(part, number, text):
        if progress:
            progress(part, number, text)

    report(0.0, *STEP_PREPARE)
    thumbnail = image.get_thumbnail(eyes.WORK_SIZE, eyes.WORK_SIZE,
                                    Gimp.PixbufTransparency.SMALL_CHECKS)
    width, height = thumbnail.get_width(), thumbnail.get_height()
    channels, stride = thumbnail.get_n_channels(), thumbnail.get_rowstride()
    pixels = thumbnail.get_pixels()  # bytes: R, G, B(, A) for each pixel, row after row
    gray = []
    for y in range(height):
        if y % 50 == 0:
            report(0.1 * y / height, *STEP_PREPARE)  # the first 10% of the bar
        row = y * stride
        for x in range(row, row + width * channels, channels):
            # The usual way to turn a colour into grey (green looks brightest to us).
            gray.append((pixels[x] * 299 + pixels[x + 1] * 587 + pixels[x + 2] * 114) // 1000)
    # The eye search fills the bar from 10% to 95%.
    found = eyes.find_eyes(gray, width, height, progress=lambda part, step: report(
        0.1 + 0.85 * part, STEP_NUMBERS[step], step), mouth_distance=mouth_distance)
    if found is None:
        return None
    report(0.95, *STEP_FRAME)
    scale = image.get_width() / width

    def to_image(point):
        return (point[0] * scale, point[1] * scale)

    face_x, face_y, face_w, face_h = found.face
    return eyes.EyesResult(to_image(found.left), to_image(found.right),
                           (face_x * scale, face_y * scale, face_w * scale, face_h * scale),
                           found.found,
                           found.mouth * scale if found.mouth is not None else None)


def eye_region(image, config, progress=None):
    """The crop frame fitted to the eyes with the chosen template.

    Returns (box, message, score): box is (left, top, right, bottom) or None;
    message is the reason when there is no box, otherwise the details of what was
    found (for DEBUG); score is the mark 1-5 in half steps (0 without a box).
    """
    template = document_template(config)
    if template is None:
        return None, _("Choose a template first: it says where the eyes go."), 0
    ratio = document_ratio(config)
    found = find_eyes_in_image(image, progress, autofit.mouth_distance(template, ratio))
    if found is None:
        return None, _("No face found: set the frame by hand."), 0
    fit = autofit.fit_to_face(found.left, found.right, found.mouth, template, ratio,
                              image.get_width(), image.get_height())
    box, exact, used_mouth = fit.box, fit.exact, fit.used_mouth
    mismatch = autofit.mouth_mismatch(found.left, found.right, found.mouth, template, ratio)
    tilt = autofit.tilt(found.left, found.right)
    score = autofit.fit_score(found.found, mismatch, fit.smaller, fit.shift, tilt)
    if found.found == 2:
        if used_mouth:
            message = _("Eyes and mouth found: the frame is fitted to them.")
        elif found.mouth is not None:
            message = _("Eyes found; the mouth did not match them, so only the eyes were used.")
        else:
            message = _("Eyes found, the mouth not: the frame is fitted to the eyes only.")
    else:
        message = {1: _("One eye found, the other one guessed: check the frame."),
                   0: _("Eyes not found, guessed from the face: check the frame.")}[found.found]
    if fit.smaller > autofit.MAX_SMALLER:
        message += "\n" + _("The face is too big for this photo and document: the frame "
                            "had to be made smaller, so the eyes are not in their place.")
    elif not exact:
        message += "\n" + _("The face is too close to the photo's edge: "
                            "the frame was moved.")
    # Numbers for the developer: eye distance, eyes vs mouth, head tilt.
    message += (f"\n[eyes {found.found}/2, eye distance {found.distance:.0f} px, "
                f"mouth {'-' if found.mouth is None else f'{found.mouth:.0f}'}, "
                f"mismatch {'-' if mismatch is None else f'{mismatch:.0%}'}, "
                f"tilt {tilt:.1f}°, smaller {fit.smaller:.0%}, shift {fit.shift:.1%}]")
    return box, message, score


def score_text(score):
    """E.g. "4.5/5" ("4,5/5" in Polish)."""
    return _("{score}/5").format(score=f"{score:g}".replace(".", _(".")))


def show_dialog(procedure, config, image):
    """Show the dialog: preview with the crop rectangle on the left, fields on the right.

    Returns False when the user cancels. On OK the rectangle is stored in the
    crop-* values of config.
    """
    gi.require_version("GimpUi", "3.0")
    from gi.repository import GimpUi, Gtk
    # Imported here, because they need GTK, which only exists with a user interface.
    from crop_preview import CropPreview
    from sheet_preview import SheetPreview

    GimpUi.init(PROCEDURE_NAME)
    # use_header_bar=0: the buttons (Cancel, Generate) go to the bottom of the window,
    # "Generate" on the right, instead of the title bar at the top (GNOME's default).
    dialog = GimpUi.ProcedureDialog(procedure=procedure, config=config, use_header_bar=0)
    dialog.set_ok_label(_("Generate"))
    # GIMP's "Help" button opens GIMP's own manual, which has nothing about this
    # plug-in (and is often not installed): hide it, "About this plug-in" helps instead.
    help_button = dialog.get_widget_for_response(Gtk.ResponseType.HELP)
    if help_button:
        help_button.set_no_show_all(True)  # show_all() must not show it again
        help_button.hide()

    # GIMP's own "Load Saved Settings" / "Save Settings" buttons (a button bar at the
    # top of the window) are replaced by our named presets: hide them.
    for child in dialog.get_content_area().get_children():
        if isinstance(child, Gtk.ButtonBox):
            child.set_no_show_all(True)
            child.hide()

    # fill_box creates a vertical box with a field for every listed parameter.
    fields = dialog.fill_box("settings-box", DIALOG_FIELDS)

    # A small copy of the image (at most PREVIEW_SIZE x PREVIEW_SIZE, same proportions).
    thumbnail = image.get_thumbnail(PREVIEW_SIZE, PREVIEW_SIZE,
                                    Gimp.PixbufTransparency.SMALL_CHECKS)
    preview = CropPreview(thumbnail, image.get_width(), image.get_height(),
                          document_ratio(config))
    preview.set_template(document_template(config))
    # Automatic crop: the eyes are found and the frame is put where the template
    # has them (the eye distance sets its size).
    fit_button = Gtk.Button(label=_("Fit to the eyes"))
    # The progress bar is shown only while the search runs.
    fit_progress = Gtk.ProgressBar(show_text=True)
    fit_progress.set_no_show_all(True)
    # The result: a bar (0-5) and the mark next to it, e.g. "Fit result: 4.5/5".
    score_label = Gtk.Label(xalign=0)
    score_bar = Gtk.LevelBar(min_value=0, max_value=5)
    score_bar.set_hexpand(True)
    # The bar's colour is set with CSS (the same colour as the mark): GTK themes
    # do not reliably colour a level bar by its value.
    score_css = Gtk.CssProvider()
    score_bar.get_style_context().add_provider(score_css,
                                               Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    score_row = Gtk.Box(spacing=8)
    score_row.pack_start(score_label, False, False, 0)
    score_row.pack_start(score_bar, True, True, 0)
    score_row.set_no_show_all(True)  # shown after the first search
    fit_status = Gtk.Label()
    fit_status.set_justify(Gtk.Justification.CENTER)
    fit_status.set_line_wrap(True)
    fit_status.set_max_width_chars(50)

    def show_progress(part, number, text):
        """Move the bar, e.g. "Step 2 of 5: Looking for the face...", and let GTK
        draw it (the search runs in this same thread, so it must give GTK a moment)."""
        fit_progress.set_fraction(part)
        fit_progress.set_text(_("Step {number} of {total}: {step}...").format(
            number=number, total=FIT_STEPS, step=_(text)))
        while Gtk.events_pending():
            Gtk.main_iteration()

    def fit_to_eyes(*ignored):
        fit_status.set_text("")
        score_row.hide()
        fit_button.set_sensitive(False)
        preview.set_sensitive(False)  # no dragging the frame while it is being placed
        fit_progress.show()
        box, message, score = eye_region(image, config, show_progress)
        show_progress(1.0, *STEP_FRAME)
        fit_progress.hide()
        preview.set_sensitive(True)
        # The result is always shown: 0/5 when nothing could be fitted.
        if box is not None:
            preview.set_box(box)
        color = "#2a8a2a" if score >= 3.5 else "#c07000" if score >= 2.5 else "#d01010"
        score_label.set_markup(_("Fit result:") + f" <b><span foreground='{color}'>"
                               f"{score_text(score)}</span></b>")
        score_bar.set_value(score)
        score_css.load_from_data(f"levelbar block.filled {{ background-color: {color}; "
                                 f"border-color: {color}; }}".encode())
        # show_all() does nothing on a widget with no_show_all set (GTK 3),
        # so the row and its parts are shown one by one.
        score_label.show()
        score_bar.show()
        score_row.show()
        if box is None:
            # Why there is no frame (no face, no template): for everyone.
            fit_status.set_markup(f"<span foreground='#d01010'>"
                                  f"{GLib.markup_escape_text(message)}</span>")
        else:
            # The details only in developer mode.
            fit_status.set_markup(f"<small>{GLib.markup_escape_text(message)}</small>"
                                  if DEBUG else "")
        update_fit_button()

    def update_fit_button(*ignored):
        """The eyes can only be matched to a template."""
        has_template = chosen_template(config) != CUSTOM
        fit_button.set_sensitive(has_template)
        fit_button.set_tooltip_text(
            _("Find the eyes and put the frame so they are where the template has them")
            if has_template else _("Choose a template first: it says where the eyes go."))

    fit_button.connect("clicked", fit_to_eyes)
    update_fit_button()

    hint = Gtk.Label(label=_("Drag the frame to move it, drag a corner or use the\n"
                             "mouse wheel to resize it, double click to reset."))
    hint.set_justify(Gtk.Justification.CENTER)
    # A short disclaimer in small grey text, the full one is in "About this plug-in".
    disclaimer = Gtk.Label()
    disclaimer.set_markup("<small><span foreground='#808080'>" + _(
        "The result is only what you see: no guarantee of print size\n"
        "or acceptance by the office. See \"About this plug-in\".") + "</span></small>")
    disclaimer.set_justify(Gtk.Justification.CENTER)
    about_button = Gtk.Button(label=_("About this plug-in") + f"  (v{VERSION})")
    about_button.connect("clicked", lambda button: show_about(dialog))
    # Resolution of the chosen rectangle, updated while the frame moves.
    resolution = Gtk.Label()
    resolution.set_justify(Gtk.Justification.CENTER)

    # The finished sheet, small, under the fields; redrawn on every change.
    sheet_preview = SheetPreview(thumbnail, image.get_width())
    sheet_title = Gtk.Label(xalign=0)
    sheet_title.set_line_wrap(True)
    sheet_title.set_max_width_chars(45)  # long error messages wrap instead of widening

    # Our own layout: [preview + hint] [fields + sheet], packed into the dialog window.
    left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    left.pack_start(preview, False, False, 0)
    left.pack_start(resolution, False, False, 0)
    left.pack_start(fit_button, False, False, 0)
    left.pack_start(fit_progress, False, False, 0)
    left.pack_start(score_row, False, False, 0)
    left.pack_start(fit_status, False, False, 0)
    left.pack_start(hint, False, False, 0)
    # pack_end = from the bottom up: the About button's lower edge lines up with
    # the lower edge of the sheet preview on the right (both are at the bottom).
    left.pack_end(about_button, False, False, 0)
    left.pack_end(disclaimer, False, False, 0)
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    row.set_border_width(12)
    row.pack_start(left, False, False, 0)
    right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    right.pack_start(presets_box(dialog, config, Gtk), False, False, 0)
    right.pack_start(fields, True, True, 0)
    right.pack_end(sheet_preview, False, False, 0)
    right.pack_end(sheet_title, False, False, 0)
    row.pack_start(right, True, True, 0)
    dialog.get_content_area().pack_start(row, True, True, 0)
    row.show_all()

    # Every function connected to a config signal, as (handler id) for disconnecting.
    # They use the dialog's widgets, so they must not run after the dialog is gone.
    handlers = []

    def on_change(field, function):
        """Call function every time the value of field changes."""
        handlers.append(config.connect(f"notify::{field}", function))

    def update_resolution(*ignored):
        """Show the chosen rectangle's DPI; red text and frame when it is too low."""
        text, too_low = resolution_text(preview.get_region(), config)
        resolution.set_markup(text)
        preview.set_warning(too_low)

    def update_sheet(*ignored):
        """Draw the sheet as "Generate" would make it now."""
        try:
            sheet_layout = sheet_layout_for(config)
        except ValueError as problem:
            message = GLib.markup_escape_text(_(str(problem)))
            sheet_title.set_markup(f"<b>{_('Sheet preview')}</b>: "
                                   f"<span foreground='#d01010'>{message}</span>")
            sheet_preview.clear()
            return
        sheet_title.set_markup(f"<b>{_('Sheet preview')}</b>: " + _(
            "{count} copies, {width:g}x{height:g} mm").format(
                count=sheet_layout.count, width=round(sheet_layout.paper_width, 1),
                height=round(sheet_layout.paper_height, 1)))
        sheet_preview.show_sheet(sheet_layout, preview.get_region(),
                                 config.get_property("cut-lines"))

    def frame_changed():
        """The crop frame moved: new resolution and new photos on the sheet."""
        update_resolution()
        update_sheet()

    def update_ratio(*ignored):
        """Another document was chosen: the rectangle takes its proportions and outline."""
        preview.set_ratio(document_ratio(config))
        preview.set_template(document_template(config))
        update_resolution()

    def template_chosen(*ignored):
        """A template sets its document size (the outline only fits that size)."""
        name = chosen_template(config)
        if name != CUSTOM:
            document = formats.DOCUMENT_TEMPLATES[name].document
            if DOCUMENT_NAMES[config.get_choice_id("document")] != document:
                config.set_property("document", nick(document))

    def document_chosen(*ignored):
        """Another document size by hand: the template no longer fits -> "Custom"."""
        name = chosen_template(config)
        if name != CUSTOM:
            document = formats.DOCUMENT_TEMPLATES[name].document
            if DOCUMENT_NAMES[config.get_choice_id("document")] != document:
                config.set_property("template", CUSTOM)

    # The order matters: first the template and document are matched, then the preview.
    on_change("template", template_chosen)
    on_change("template", update_fit_button)
    on_change("document", document_chosen)
    for field in ("template", "document", "document-width", "document-height"):
        on_change(field, update_ratio)
    # The DPI also depends on the unit of a custom size and on the limit itself.
    for field in ("document-unit", "min-dpi"):
        on_change(field, update_resolution)
    # Everything that changes the sheet (connected last, so the crop frame has
    # already taken the new proportions when the sheet is drawn).
    for field in DIALOG_FIELDS:
        on_change(field, update_sheet)
    preview.on_change = frame_changed  # called on every move of the frame
    frame_changed()

    def update_custom_fields(*ignored):
        """Show the width/height/unit fields only when "Custom" is chosen."""
        for list_field, extra_fields in CUSTOM_FIELDS.items():
            is_custom = config.get_property(list_field) == CUSTOM
            for field in extra_fields:
                # get_widget returns the field that fill() already created
                dialog.get_widget(field, GObject.TYPE_NONE).set_visible(is_custom)

    # "notify::document" is a signal GIMP sends every time the value changes.
    # *ignored in update_custom_fields swallows the extra arguments of the signal.
    for list_field in CUSTOM_FIELDS:
        on_change(list_field, update_custom_fields)
    # Also when the dialog appears: showing a window shows all its fields again.
    dialog.connect("show", update_custom_fields)
    update_custom_fields()

    ok = dialog.run()
    for handler in handlers:
        config.disconnect(handler)
    if ok:
        for field, value in zip(CROP_FIELDS, preview.get_region()):
            config.set_property(field, value)
    dialog.destroy()
    return ok


def presets_box(dialog, config, Gtk):
    """The "Saved settings" section: a list of saved presets with Load, Delete
    and "Save as..." buttons. Returns the box to put into the dialog.
    """
    title = Gtk.Label(xalign=0)
    title.set_markup(f"<b>{_('Saved settings')}</b>")
    names = Gtk.ComboBoxText()
    names.set_tooltip_text(_("Choose saved settings, then Load or Delete"))
    load_button = Gtk.Button(label=_("Load"))
    delete_button = Gtk.Button(label=_("Delete"))
    save_button = Gtk.Button(label=_("Save as..."))
    # The settings loaded (or saved) last: their name and their template + document
    # size. While those two stay the same, "Save as..." suggests this name again.
    current = {"name": None, "key": None}

    def template_and_document():
        return chosen_template(config), str(document_size(config))

    def show_problem(problem):
        message = Gtk.MessageDialog(transient_for=dialog, modal=True,
                                    message_type=Gtk.MessageType.ERROR,
                                    buttons=Gtk.ButtonsType.CLOSE, text=str(problem))
        message.run()
        message.destroy()

    def refresh(select=None):
        """Fill the list again from the file, and choose `select` in it."""
        names.remove_all()
        try:
            saved = presets.load_presets(presets_file())
        except ValueError as problem:
            show_problem(problem)
            saved = {}
        for name in saved:
            names.append(name, name)  # (id, text): both are the name
        if select in saved:
            names.set_active_id(select)
        update_buttons()

    def update_buttons(*ignored):
        """Load and Delete work only when something is chosen in the list."""
        chosen = names.get_active_id() is not None
        load_button.set_sensitive(chosen)
        delete_button.set_sensitive(chosen)

    def load(*ignored):
        name = names.get_active_id()
        try:
            values = presets.load_presets(presets_file()).get(name, {})
        except ValueError as problem:
            show_problem(problem)
            return
        for field in PRESET_FIELDS:
            if field in values:
                try:
                    config.set_property(field, values[field])
                except (TypeError, ValueError):
                    pass  # e.g. an entry that no longer exists in a list: keep the field
        current.update(name=name, key=template_and_document())

    def delete(*ignored):
        name = names.get_active_id()
        question = Gtk.MessageDialog(
            transient_for=dialog, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.YES_NO,
            text=_("Delete the saved settings \"{name}\"?").format(name=name))
        answer = question.run()
        question.destroy()
        if answer == Gtk.ResponseType.YES:
            presets.delete_preset(presets_file(), name)
            if current["name"] == name:
                current.update(name=None, key=None)
            refresh()

    def save(*ignored):
        # Same template and document size as the loaded settings: suggest their name
        # (other options may have changed, saving then updates those settings).
        if current["name"] and current["key"] == template_and_document():
            suggestion = current["name"]
        else:
            suggestion = suggested_preset_name(config)
        name = ask_preset_name(dialog, Gtk, suggestion,
                               existing=[row[0] for row in names.get_model()])
        if name:
            values = {field: config.get_property(field) for field in PRESET_FIELDS}
            try:
                presets.add_preset(presets_file(), name, values)
            except (OSError, ValueError) as problem:
                show_problem(problem)
                return
            current.update(name=name.strip(), key=template_and_document())
            refresh(select=name.strip())

    names.connect("changed", update_buttons)
    load_button.connect("clicked", load)
    delete_button.connect("clicked", delete)
    save_button.connect("clicked", save)
    refresh()

    buttons = Gtk.Box(spacing=6)
    for button in (load_button, delete_button, save_button):
        buttons.pack_start(button, True, True, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_margin_bottom(6)
    box.pack_start(title, False, False, 0)
    box.pack_start(names, False, False, 0)
    box.pack_start(buttons, False, False, 0)
    return box


def suggested_preset_name(config):
    """E.g. "PL 35x45 mm on 10x15": template, document size and paper."""
    template = chosen_template(config)
    paper_name, paper = chosen_size(config, "paper", formats.PAPERS)
    return presets.suggest_name(None if template == CUSTOM else template,
                                str(document_size(config)),
                                str(paper) if paper_name == CUSTOM else paper_name,
                                on=_("on"))


def ask_preset_name(parent, Gtk, suggestion, existing):
    """A small window asking for the name of the saved settings.

    The suggestion is already typed in, with the cursor at its end, so you can
    add to it or change it. Returns the name, or None when cancelled.
    """
    window = Gtk.Dialog(title=_("Save settings"), transient_for=parent, modal=True)
    window.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
    window.add_button(_("_Save"), Gtk.ResponseType.OK)
    window.set_default_response(Gtk.ResponseType.OK)  # Enter = Save

    entry = Gtk.Entry(text=suggestion, activates_default=True, width_chars=40)
    note = Gtk.Label(xalign=0)

    def check_name(*ignored):
        """Warn when the name is already used; no saving with an empty name."""
        name = entry.get_text().strip()
        note.set_markup("<small>" + _("Saved settings with this name will be replaced.")
                        + "</small>" if name in existing else "")
        window.set_response_sensitive(Gtk.ResponseType.OK, bool(name))

    entry.connect("changed", check_name)
    check_name()

    box = window.get_content_area()
    box.set_spacing(6)
    box.set_border_width(12)
    box.pack_start(Gtk.Label(label=_("Name:"), xalign=0), False, False, 0)
    box.pack_start(entry, False, False, 0)
    box.pack_start(note, False, False, 0)
    window.show_all()
    entry.grab_focus_without_selecting()
    entry.set_position(-1)  # cursor at the end of the suggested name

    answer = window.run()
    name = entry.get_text().strip()
    window.destroy()
    return name if answer == Gtk.ResponseType.OK and name else None


def show_about(parent):
    """A small window with what the plug-in is for and the disclaimer."""
    from gi.repository import Gtk
    window = Gtk.MessageDialog(transient_for=parent, modal=True,
                               message_type=Gtk.MessageType.INFO,
                               buttons=Gtk.ButtonsType.CLOSE)
    window.set_title(_("About this plug-in"))
    window.set_markup(about_text() + f"\n\n<small>{_('Version')} {VERSION}"
                      f" · <a href=\"{SUPPORT_URL}\">{_('Support the project (PayPal)')}</a></small>")
    window.run()
    window.destroy()


def prepare_photo(image, doc_w_mm, doc_h_mm, region=None):
    """Make a temporary copy of the image: one layer, RGB, cropped to the document.

    region - (left, top, width, height) chosen in the preview, or None for the
             biggest centered rectangle. The original image is never changed.
    """
    photo = image.duplicate()
    if photo.get_base_type() != Gimp.ImageBaseType.RGB:
        photo.convert_rgb()  # grayscale / indexed -> RGB
    # flatten() merges all layers into one and fills transparency
    # with the background color (set to white in run()).
    photo.flatten()

    if region is not None:
        left, top, width, height = region
        photo.crop(width, height, left, top)

    # Rounding to whole pixels may leave the region a pixel off the exact
    # proportions; this removes that pixel (or, without a region, crops from the center).
    left, top, right, bottom = crop.crop_box(photo.get_width(), photo.get_height(),
                                             doc_w_mm, doc_h_mm)
    if (right - left, bottom - top) != (photo.get_width(), photo.get_height()):
        # Image.crop(new width, new height, offset x, offset y)
        photo.crop(right - left, bottom - top, left, top)
    return photo


def chosen_size(config, field, known):
    """The size chosen in a list: from `known` (a dictionary) or a custom one.

    Returns (name, value): the value comes from `known`, or for "Custom"
    it is a formats.Size built from the width, height and unit fields.
    """
    name = (DOCUMENT_NAMES if field == "document" else PAPER_NAMES)[config.get_choice_id(field)]
    if name != CUSTOM:
        return name, known[name]
    size = formats.Size(config.get_property(f"{field}-width"),
                        config.get_property(f"{field}-height"),
                        UNIT_NAMES[config.get_choice_id(f"{field}-unit")])
    return name, size


def draw_cut_lines(sheet, background, sheet_layout, dpi):
    """Draw 1 px cut lines: select thin rectangles and fill them with grey."""
    xs, ys = layout.cut_lines_px(sheet_layout, dpi)
    width, height = sheet.get_width(), sheet.get_height()

    Gimp.Selection.none(sheet)
    # ADD = add each rectangle to the selection (instead of replacing it)
    for x in xs:
        sheet.select_rectangle(Gimp.ChannelOps.ADD, x, 0, 1, height)
    for y in ys:
        sheet.select_rectangle(Gimp.ChannelOps.ADD, 0, y, width, 1)

    Gimp.context_set_foreground(Gegl.Color.new(CUT_LINE_COLOR))
    background.edit_fill(Gimp.FillType.FOREGROUND)  # fills only the selected area
    Gimp.Selection.none(sheet)


def build_sheet(photo, sheet_layout, dpi, cut_lines):
    """Create the sheet as a new GIMP image and return it."""
    sheet_w = units.mm_to_px(sheet_layout.paper_width, dpi)
    sheet_h = units.mm_to_px(sheet_layout.paper_height, dpi)
    photo_w = units.mm_to_px(sheet_layout.photo_width, dpi)
    photo_h = units.mm_to_px(sheet_layout.photo_height, dpi)

    sheet = Gimp.Image.new(sheet_w, sheet_h, Gimp.ImageBaseType.RGB)
    # The resolution is stored in the file, so a printing program knows the real size.
    sheet.set_resolution(dpi, dpi)

    background = Gimp.Layer.new(sheet, _("Paper"), sheet_w, sheet_h,
                                Gimp.ImageType.RGB_IMAGE, 100, Gimp.LayerMode.NORMAL)
    sheet.insert_layer(background, None, 0)  # None = no layer group, 0 = on top
    background.fill(Gimp.FillType.WHITE)

    # Lines are drawn BEFORE the photos: anything under a photo gets covered.
    if cut_lines:
        draw_cut_lines(sheet, background, sheet_layout, dpi)

    # Scale the photo once to the exact size in pixels.
    photo.scale(photo_w, photo_h)
    source_layer = photo.get_layers()[0]

    # One layer per copy, moved to its position. new_from_drawable copies
    # a layer from another image into the sheet.
    for number, (x, y) in enumerate(layout.positions_px(sheet_layout, dpi), start=1):
        copy = Gimp.Layer.new_from_drawable(source_layer, sheet)
        copy.set_name(_("Photo {number}").format(number=number))
        sheet.insert_layer(copy, None, 0)
        copy.set_offsets(x, y)

    # Merge everything into one layer, ready to print or export.
    sheet.flatten()
    return sheet


def run(procedure, run_mode, image, drawables, config, data):
    """Called by GIMP when the user picks the menu item."""
    if run_mode == Gimp.RunMode.INTERACTIVE and not show_dialog(procedure, config, image):
        return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, GLib.Error())

    # Read the values from the dialog.
    document = chosen_document(config)
    dpi = config.get_property("dpi")
    cut_lines = config.get_property("cut-lines")
    min_dpi = config.get_property("min-dpi")
    region = tuple(config.get_property(field) for field in CROP_FIELDS)
    # A script (no dialog) may ask for the automatic crop instead of a rectangle.
    if run_mode != Gimp.RunMode.INTERACTIVE and config.get_property("auto-fit"):
        box, message, score = eye_region(image, config)
        if box is None:
            return error(procedure, message)
        region = crop.box_to_pixels(box, image.get_width(), image.get_height())
    # Width 0 or a rectangle outside this image (e.g. remembered from another
    # image when repeating the filter): use the biggest centered rectangle.
    if not crop.region_is_valid(*region, image.get_width(), image.get_height()):
        region = None

    # 1. Geometry (pure math from core/layout.py, the same as in the CLI).
    try:
        sheet_layout = sheet_layout_for(config)
    except ValueError as problem:
        return error(procedure, _(str(problem)))

    # context_push / context_pop: our color changes do not leak into the user's GIMP.
    Gimp.context_push()
    try:
        Gimp.context_set_background(Gegl.Color.new("white"))
        # LoHalo gives a sharp result, especially when scaling down.
        Gimp.context_set_interpolation(Gimp.InterpolationType.LOHALO)

        # 2. Copy and crop the photo to the document's proportions.
        photo = prepare_photo(image, sheet_layout.photo_width, sheet_layout.photo_height,
                              region)
        try:
            # 3. Check the resolution, like the CLI does.
            photo_dpi = quality.effective_dpi(photo.get_width(), photo.get_height(),
                                              sheet_layout.photo_width,
                                              sheet_layout.photo_height)
            if photo_dpi < min_dpi:
                return error(procedure, _(
                    "Resolution too low: {dpi} DPI at {size}, minimum is {min_dpi} DPI. "
                    "Use a better scan, or lower the 'Minimum photo DPI' limit (0 = no check)."
                ).format(dpi=f"{photo_dpi:.0f}", size=document.size, min_dpi=min_dpi))

            # 4. Build the sheet and open it in a new window.
            sheet = build_sheet(photo, sheet_layout, dpi, cut_lines)
        finally:
            photo.delete()  # the temporary copy is not needed any more
    finally:
        Gimp.context_pop()

    # Open the sheet in a new window. In batch mode (no user interface,
    # e.g. a script) there are no windows, so this step is skipped.
    if run_mode != Gimp.RunMode.NONINTERACTIVE:
        Gimp.Display.new(sheet)
        Gimp.displays_flush()
    return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


def add_custom_size_fields(procedure, field, label, width, height):
    """Add width, height and unit fields for a custom document or paper size.

    They are shown in the dialog only when "Custom..." is chosen (see show_dialog).
    """
    label = _(label)
    procedure.add_double_argument(f"{field}-width", _("{label} width").format(label=label),
                                  _("Custom width"), 0.01, 1000.0, width,
                                  GObject.ParamFlags.READWRITE)
    procedure.add_double_argument(f"{field}-height", _("{label} height").format(label=label),
                                  _("Custom height"), 0.01, 1000.0, height,
                                  GObject.ParamFlags.READWRITE)
    procedure.add_choice_argument(f"{field}-unit", _("{label} unit").format(label=label),
                                  _("Unit of the custom size"),
                                  make_choice(UNIT_NAMES), "mm",
                                  GObject.ParamFlags.READWRITE)


class IdPhotoPrintSheet(Gimp.PlugIn):
    """Registers the plug-in in GIMP: its name, menu entry and parameters."""

    def do_set_i18n(self, name):
        return False  # no translations of our own (avoids warnings in GIMP's log)

    def do_query_procedures(self):
        return [PROCEDURE_NAME]

    def do_create_procedure(self, name):
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, run, None)
        procedure.set_image_types("*")
        # Available whenever an image is open (with one, many or no layers selected).
        procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE
                                       | Gimp.ProcedureSensitivityMask.DRAWABLES
                                       | Gimp.ProcedureSensitivityMask.NO_DRAWABLES)
        procedure.set_menu_label(_("_Print Sheet..."))
        # "Filters" is translated by GIMP itself (Filtry); our submenu by us.
        procedure.add_menu_path("<Image>/Filters/" + _("Documents"))
        # The long help text is the "About" text without the <b> tags.
        procedure.set_documentation(
            _("Print sheet with copies of a portrait photo"),
            about_text().replace("<b>", "").replace("</b>", "")
            + f"\n\nSupport: {SUPPORT_URL}",
            name)
        procedure.set_attribution("id-photo-print-sheet", "id-photo-print-sheet",
                                  f"2026, version {VERSION}")

        # Parameters = fields in the dialog. Arguments: name, label, help text,
        # (range,) default value, flags. "_" marks the keyboard shortcut letter.
        template_labels = [_(t.label) for t in formats.DOCUMENT_TEMPLATES.values()]
        procedure.add_choice_argument("template", _("_Template"),
                                      _("Official guidelines: sets the document size and "
                                        "shows the head outline"),
                                      make_choice(TEMPLATE_NAMES,
                                                  [_("Custom (no outline)")] + template_labels),
                                      CUSTOM, GObject.ParamFlags.READWRITE)
        documents = [f"{name}  ({doc.size})" for name, doc in formats.DOCUMENTS.items()]
        procedure.add_choice_argument("document", _("_Document"), _("Photo format"),
                                      make_choice(DOCUMENT_NAMES, documents + [_("Custom...")]),
                                      nick("35x45"), GObject.ParamFlags.READWRITE)
        add_custom_size_fields(procedure, "document", "Document", 35.0, 45.0)
        papers = [f"{name}  ({size})" for name, size in formats.PAPERS.items()]
        procedure.add_choice_argument("paper", _("_Paper"), _("Paper size"),
                                      make_choice(PAPER_NAMES, papers + [_("Custom...")]),
                                      nick("10x15"), GObject.ParamFlags.READWRITE)
        add_custom_size_fields(procedure, "paper", "Paper", 100.0, 150.0)
        procedure.add_int_argument("dpi", _("D_PI"), _("Print resolution"),
                                   72, 1200, 300, GObject.ParamFlags.READWRITE)
        procedure.add_double_argument("gap", _("_Gap (mm)"), _("Gap between photos in mm"),
                                      0.0, 50.0, 0.0, GObject.ParamFlags.READWRITE)
        procedure.add_double_argument("margin", _("_Margin (mm)"),
                                      _("Margin from the paper edges in mm"),
                                      0.0, 50.0, 0.0, GObject.ParamFlags.READWRITE)
        procedure.add_choice_argument("orientation", _("_Orientation"),
                                      _("Paper orientation (auto: more copies wins)"),
                                      make_choice(ORIENTATIONS, [_(o) for o in ORIENTATIONS]),
                                      "auto",
                                      GObject.ParamFlags.READWRITE)
        procedure.add_choice_argument("align", _("_Align"),
                                      _("Where to place the photos (auto: corner without "
                                        "gap and cut lines, otherwise center)"),
                                      make_choice(ALIGNMENTS, [_(a) for a in ALIGNMENTS]),
                                      "corner",
                                      GObject.ParamFlags.READWRITE)
        procedure.add_boolean_argument("cut-lines", _("_Cut lines"), _("Draw thin cut lines"),
                                       True, GObject.ParamFlags.READWRITE)
        # The crop rectangle (set in the preview, see CROP_FIELDS).
        for field, label in zip(CROP_FIELDS, ("left", "top", "width", "height")):
            # Not shown in the dialog, so not translated.
            procedure.add_int_argument(field, f"Crop {label}",
                                       f"Crop rectangle {label} in image pixels "
                                       f"(width 0 = biggest centered rectangle)",
                                       0, 1_000_000, 0, GObject.ParamFlags.READWRITE)
        # Only for scripts: in the dialog there is the "Fit to the eyes" button.
        procedure.add_boolean_argument("auto-fit", "Auto-fit",
                                       "Crop by the eyes using the template "
                                       "(non-interactive runs only)",
                                       False, GObject.ParamFlags.READWRITE)
        procedure.add_int_argument("min-dpi", _("Mi_nimum photo DPI"),
                                   _("Reject photos with a lower resolution at the "
                                     "document size (0 = no check)"),
                                   0, 1200, 300, GObject.ParamFlags.READWRITE)
        return procedure


# Start the plug-in. GIMP runs this file as a separate program.
Gimp.main(IdPhotoPrintSheet.__gtype__, sys.argv)
