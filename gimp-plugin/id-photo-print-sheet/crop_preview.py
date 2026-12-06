"""Preview of the photo with a crop rectangle that the user can move and resize.

A GTK 3 widget (no GIMP API here), used in the plug-in's dialog:
- drag inside the rectangle  -> move it
- drag a corner handle       -> resize it (the opposite corner stays in place)
- mouse wheel                -> make it bigger / smaller around its center
- double click               -> back to the biggest centered rectangle

The rectangle always keeps the document's proportions. The math lives in
core/crop.py; this file only draws and turns mouse positions into image pixels.

For a document with a head outline template (core/templates.py) the frame shows
the outline from the official example instead of the lines dividing it into thirds:
outside the outline the photo is slightly darker, and the outline, the eye centers,
the nose, the mouth and the jaw line are drawn in white.
"""

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gtk  # noqa: E402

from core import crop, templates  # noqa: E402

PADDING = 8          # empty space around the photo, in screen pixels
HANDLE_SIZE = 10     # size of the corner squares, in screen pixels
GRAB_DISTANCE = 12   # how close to a corner the mouse must be to grab it
MIN_BOX = 20         # smallest rectangle width, in screen pixels
ZOOM_STEP = 1.1      # one wheel step = 10% bigger or smaller

# Mouse cursors (standard names) for each corner, and for moving.
CORNER_CURSORS = ("nw-resize", "ne-resize", "se-resize", "sw-resize")
MOVE_CURSOR = "move"

OUTSIDE_FRAME_SHADE = 0.55    # how dark the photo is outside the frame (0-1)
OUTSIDE_OUTLINE_SHADE = 0.25  # how dark it is inside the frame, outside the head outline
EYE_DOT_RADIUS = 3            # in screen pixels


class CropPreview(Gtk.DrawingArea):
    """Shows a thumbnail of the image and the crop rectangle on top of it."""

    def __init__(self, thumbnail, img_w, img_h, ratio):
        """thumbnail - GdkPixbuf, a small copy of the image
        img_w, img_h - real image size in pixels (the rectangle is kept in these units)
        ratio        - document width / height
        """
        super().__init__()
        self.thumbnail = thumbnail
        self.img_w = img_w
        self.img_h = img_h
        self.ratio = ratio
        # How many screen pixels one image pixel takes in the preview.
        self.scale = thumbnail.get_width() / img_w
        self.box = crop.largest_box(img_w, img_h, ratio)
        self.template = None  # a head outline template (dictionary) or None
        self.warning = False  # True = draw the frame in red (e.g. resolution too low)
        # A function called with no arguments every time the rectangle changes.
        self.on_change = None

        # What the mouse is doing: None, "move" or "resize".
        self.mode = None
        self.anchor = None       # fixed corner while resizing (image pixels)
        self.grab_offset = None  # mouse position relative to the box center while moving

        self.set_size_request(thumbnail.get_width() + 2 * PADDING,
                              thumbnail.get_height() + 2 * PADDING)
        # A DrawingArea gets no mouse events unless we ask for them.
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK
                        | Gdk.EventMask.BUTTON_RELEASE_MASK
                        | Gdk.EventMask.POINTER_MOTION_MASK
                        | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("button-release-event", self.on_release)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("scroll-event", self.on_scroll)

    # --- public -------------------------------------------------------------

    def get_region(self):
        """The chosen rectangle in whole image pixels: (left, top, width, height)."""
        return crop.box_to_pixels(self.box, self.img_w, self.img_h)

    def set_ratio(self, ratio):
        """A different document was chosen: keep the center and height, change the width."""
        if ratio == self.ratio:
            return
        left, top, right, bottom = self.box
        self.ratio = ratio
        height = bottom - top
        self.box = crop.fit_box((left + right) / 2, (top + bottom) / 2,
                                height * ratio, ratio, self.img_w, self.img_h,
                                self.min_width())
        self.changed()

    def set_box(self, box):
        """Put the frame at box = (left, top, right, bottom) in image pixels
        (e.g. found automatically from the eyes)."""
        self.box = box
        self.changed()

    def set_warning(self, warning):
        """Draw the frame in red (True) or white (False)."""
        if warning != self.warning:
            self.warning = warning
            self.queue_draw()

    def changed(self):
        """The rectangle has changed: redraw it and tell on_change about it."""
        self.queue_draw()  # ask GTK to redraw the widget
        if self.on_change:
            self.on_change()

    def set_template(self, template):
        """Show this head outline template in the frame (None = the thirds lines)."""
        self.template = template
        self.queue_draw()

    # --- coordinates ----------------------------------------------------------

    def offset(self):
        """Top-left corner of the thumbnail inside the widget (it is centered)."""
        x = (self.get_allocated_width() - self.thumbnail.get_width()) / 2
        y = (self.get_allocated_height() - self.thumbnail.get_height()) / 2
        return x, y

    def to_image(self, x, y):
        """Widget (screen) position -> image pixels."""
        off_x, off_y = self.offset()
        return (x - off_x) / self.scale, (y - off_y) / self.scale

    def to_screen(self, x, y):
        """Image pixels -> widget (screen) position."""
        off_x, off_y = self.offset()
        return x * self.scale + off_x, y * self.scale + off_y

    def corners(self):
        """The 4 corners on screen, clockwise from top-left."""
        left, top, right, bottom = self.box
        return [self.to_screen(left, top), self.to_screen(right, top),
                self.to_screen(right, bottom), self.to_screen(left, bottom)]

    def corner_at(self, x, y):
        """Number of the corner (0-3) near the mouse, or None."""
        for number, (corner_x, corner_y) in enumerate(self.corners()):
            if abs(x - corner_x) <= GRAB_DISTANCE and abs(y - corner_y) <= GRAB_DISTANCE:
                return number
        return None

    def is_inside(self, x, y):
        left, top, right, bottom = self.box
        image_x, image_y = self.to_image(x, y)
        return left <= image_x <= right and top <= image_y <= bottom

    def min_width(self):
        return MIN_BOX / self.scale

    # --- drawing ------------------------------------------------------------

    def on_draw(self, widget, cr):
        """Paint the thumbnail, darken everything outside the box, draw the box.

        cr is a cairo context: cairo is the drawing library GTK uses.
        """
        off_x, off_y = self.offset()
        Gdk.cairo_set_source_pixbuf(cr, self.thumbnail, off_x, off_y)
        cr.paint()

        thumb_w = self.thumbnail.get_width()
        thumb_h = self.thumbnail.get_height()
        (x1, y1), _, (x2, y2), _ = self.corners()

        # Darken outside the box: a big rectangle with a hole ("even-odd" rule:
        # where two shapes overlap, nothing is filled).
        cr.set_fill_rule(1)  # 1 = cairo.FILL_RULE_EVEN_ODD
        cr.rectangle(off_x, off_y, thumb_w, thumb_h)
        cr.rectangle(x1, y1, x2 - x1, y2 - y1)
        cr.set_source_rgba(0, 0, 0, OUTSIDE_FRAME_SHADE)
        cr.fill()

        if self.template:
            self.draw_template(cr, (x1, y1, x2, y2))
        else:
            self.draw_thirds(cr, (x1, y1, x2, y2))

        # The box border and the corner handles.
        cr.set_fill_rule(0)  # 0 = cairo.FILL_RULE_WINDING, the normal rule
        if self.warning:
            cr.set_source_rgb(0.9, 0.1, 0.1)  # red
        else:
            cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2)
        cr.rectangle(x1, y1, x2 - x1, y2 - y1)
        cr.stroke()
        half = HANDLE_SIZE / 2
        for corner_x, corner_y in self.corners():
            cr.rectangle(corner_x - half, corner_y - half, HANDLE_SIZE, HANDLE_SIZE)
        cr.fill()
        return False

    def draw_thirds(self, cr, box):
        """Lines dividing the box into thirds (help to place the face)."""
        x1, y1, x2, y2 = box
        cr.set_source_rgba(1, 1, 1, 0.35)
        cr.set_line_width(1)
        for part in (1, 2):
            x = x1 + (x2 - x1) * part / 3
            y = y1 + (y2 - y1) * part / 3
            cr.move_to(x, y1)
            cr.line_to(x, y2)
            cr.move_to(x1, y)
            cr.line_to(x2, y)
        cr.stroke()

    def draw_template(self, cr, box):
        """The head outline: darker outside it, white lines and eye dots on top."""
        def path(points, closed):
            """Add a line through the points to cairo's current path."""
            points = templates.to_box(points, box)
            cr.move_to(*points[0])
            for point in points[1:]:
                cr.line_to(*point)
            if closed:
                cr.close_path()

        # Shade between the frame and the outline (even-odd rule, like above).
        x1, y1, x2, y2 = box
        cr.rectangle(x1, y1, x2 - x1, y2 - y1)
        path(self.template["outline"], closed=True)
        cr.set_source_rgba(0, 0, 0, OUTSIDE_OUTLINE_SHADE)
        cr.fill()

        # Every line is drawn twice: wide and dark, then thin and white on top,
        # so it is visible on both a light and a dark photo.
        for color, width in (((0, 0, 0, 0.6), 3), ((1, 1, 1, 0.95), 1.5)):
            cr.set_source_rgba(*color)
            cr.set_line_width(width)
            for name, closed in templates.SHAPES.items():
                path(self.template[name], closed)
                cr.stroke()
            for x, y in templates.to_box(self.template["eyes"], box):
                cr.arc(x, y, EYE_DOT_RADIUS + (width - 1.5) / 2, 0, 6.2832)  # full circle
                cr.fill()

    # --- mouse --------------------------------------------------------------

    def on_press(self, widget, event):
        if event.button != 1:  # only the left mouse button
            return False
        if event.type == Gdk.EventType._2BUTTON_PRESS:  # double click
            self.box = crop.largest_box(self.img_w, self.img_h, self.ratio)
            self.mode = None
            self.changed()
            return True

        corner = self.corner_at(event.x, event.y)
        if corner is not None:
            # The opposite corner (2 steps further clockwise) stays in place.
            left, top, right, bottom = self.box
            opposite = [(left, top), (right, top), (right, bottom), (left, bottom)]
            self.anchor = opposite[(corner + 2) % 4]
            self.mode = "resize"
        elif self.is_inside(event.x, event.y):
            left, top, right, bottom = self.box
            image_x, image_y = self.to_image(event.x, event.y)
            self.grab_offset = (image_x - (left + right) / 2, image_y - (top + bottom) / 2)
            self.mode = "move"
        return True

    def on_release(self, widget, event):
        self.mode = None
        return True

    def on_motion(self, widget, event):
        image_x, image_y = self.to_image(event.x, event.y)
        if self.mode == "move":
            left, top, right, bottom = self.box
            self.box = crop.fit_box(image_x - self.grab_offset[0],
                                    image_y - self.grab_offset[1],
                                    right - left, self.ratio, self.img_w, self.img_h,
                                    self.min_width())
            self.changed()
        elif self.mode == "resize":
            box = crop.resize_box(self.anchor[0], self.anchor[1], image_x, image_y,
                                  self.ratio, self.img_w, self.img_h, self.min_width())
            if box is not None:
                self.box = box
                self.changed()
        else:
            self.update_cursor(event.x, event.y)
        return True

    def on_scroll(self, widget, event):
        if event.direction == Gdk.ScrollDirection.UP:
            factor = ZOOM_STEP
        elif event.direction == Gdk.ScrollDirection.DOWN:
            factor = 1 / ZOOM_STEP
        else:
            return False
        left, top, right, bottom = self.box
        self.box = crop.fit_box((left + right) / 2, (top + bottom) / 2,
                                (right - left) * factor, self.ratio,
                                self.img_w, self.img_h, self.min_width())
        self.changed()
        return True

    def update_cursor(self, x, y):
        """Show a resize cursor over a corner, a move cursor inside the box."""
        window = self.get_window()
        if window is None:
            return
        corner = self.corner_at(x, y)
        if corner is not None:
            name = CORNER_CURSORS[corner]
        elif self.is_inside(x, y):
            name = MOVE_CURSOR
        else:
            window.set_cursor(None)  # normal arrow
            return
        window.set_cursor(Gdk.Cursor.new_from_name(window.get_display(), name))
