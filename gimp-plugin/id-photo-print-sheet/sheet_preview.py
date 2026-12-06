"""Small preview of the finished sheet: the paper with all copies of the cropped photo.

A GTK 3 widget (no GIMP API here), used in the plug-in's dialog. The dialog calls
show_sheet() every time a setting or the crop frame changes, so the preview always
shows what "Generate" will make.

The layout comes from core/layout.py, the same code that builds the real sheet.
Trick: we ask it for positions in pixels at a "DPI" that makes the paper exactly
as big as the preview, so the photos land where they will be on the real sheet.
"""

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from core import layout, units  # noqa: E402

MAX_WIDTH = 350    # the preview fits in this many screen pixels
MAX_HEIGHT = 300
CUT_LINE_GREY = 180 / 255  # the same light grey as the real cut lines


class SheetPreview(Gtk.DrawingArea):
    """Draws the paper, the photo copies and the cut lines, scaled down."""

    def __init__(self, thumbnail, img_w):
        """thumbnail - GdkPixbuf, a small copy of the image (the same as in CropPreview)
        img_w        - real image width in pixels, to turn the crop region into
                       thumbnail pixels
        """
        super().__init__()
        self.thumbnail = thumbnail
        self.thumb_scale = thumbnail.get_width() / img_w
        self.sheet_layout = None
        self.region = None     # (left, top, width, height) in image pixels
        self.cut_lines = False
        # The widget is exactly as big as the paper drawn in it (no empty space
        # around), so it sits right under its title and its bottom edge is the paper's.
        self.set_halign(Gtk.Align.START)
        self.set_size_request(MAX_WIDTH, MAX_HEIGHT)
        self.connect("draw", self.on_draw)

    def show_sheet(self, sheet_layout, region, cut_lines):
        self.sheet_layout = sheet_layout
        self.region = region
        self.cut_lines = cut_lines
        # Screen pixels per mm, so the paper fills MAX_WIDTH x MAX_HEIGHT
        # but keeps its proportions.
        per_mm = min(MAX_WIDTH / sheet_layout.paper_width,
                     MAX_HEIGHT / sheet_layout.paper_height)
        self.set_size_request(round(sheet_layout.paper_width * per_mm),
                              round(sheet_layout.paper_height * per_mm))
        self.queue_draw()  # ask GTK to call on_draw soon

    def clear(self):
        """Show nothing (e.g. no photo fits; the dialog says why)."""
        self.sheet_layout = None
        self.queue_draw()

    def on_draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        if self.sheet_layout is None:
            return

        sheet = self.sheet_layout
        # Screen pixels per mm (the widget already has the paper's proportions).
        per_mm = min(width / sheet.paper_width, height / sheet.paper_height)
        dpi = per_mm * units.MM_PER_INCH  # the "DPI" at which the paper is preview-sized
        paper_w = units.mm_to_px(sheet.paper_width, dpi)
        paper_h = units.mm_to_px(sheet.paper_height, dpi)
        photo_w = units.mm_to_px(sheet.photo_width, dpi)
        photo_h = units.mm_to_px(sheet.photo_height, dpi)

        # The paper fills the widget; a thin dark border is drawn at the end.
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(0, 0, paper_w, paper_h)
        cr.fill()

        if self.cut_lines:
            xs, ys = layout.cut_lines_px(sheet, dpi)
            cr.set_source_rgb(CUT_LINE_GREY, CUT_LINE_GREY, CUT_LINE_GREY)
            for x in xs:
                cr.rectangle(x, 0, 1, paper_h)
            for y in ys:
                cr.rectangle(0, y, paper_w, 1)
            cr.fill()

        # The crop region in thumbnail pixels.
        left, top, region_w, region_h = (value * self.thumb_scale for value in self.region)
        for x, y in layout.positions_px(sheet, dpi):
            cr.save()
            cr.rectangle(x, y, photo_w, photo_h)
            cr.clip()  # draw only inside this photo's place
            # Move and scale the thumbnail so the crop region fills the photo's place.
            cr.translate(x, y)
            cr.scale(photo_w / region_w, photo_h / region_h)
            Gdk.cairo_set_source_pixbuf(cr, self.thumbnail, -left, -top)
            cr.paint()
            cr.restore()

        cr.set_source_rgb(0.35, 0.35, 0.35)
        cr.set_line_width(1)
        cr.rectangle(0.5, 0.5, paper_w - 1, paper_h - 1)
        cr.stroke()
