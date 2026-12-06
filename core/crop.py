"""Cropping a photo to the document's aspect ratio.

Pure math on pixel sizes: no Pillow and no GIMP.
We never add pixels: only the dimension that is too large gets cropped.
"""

# Where to crop from when the photo is too wide (crop_x) or too tall (crop_y).
# "center" crops evenly from both sides. For an odd number of pixels
# the extra pixel is taken from the left (width) or the bottom (height).
CROP_X = ("center", "left", "right")
CROP_Y = ("center", "top", "bottom")


def excess_pixels(img_w, img_h, doc_w, doc_h):
    """Find which dimension is too large for the document's proportions.

    img_w, img_h - photo size in pixels
    doc_w, doc_h - document size (any unit, only the ratio matters)

    Returns (axis, pixels): axis is "width", "height" or None,
    pixels is how many pixels must be removed from that dimension.
    """
    # Compare ratios by cross-multiplying: img_w / img_h > doc_w / doc_h
    # means the photo is too wide. This avoids dividing.
    if img_w * doc_h > img_h * doc_w:
        target_w = round(img_h * doc_w / doc_h)
        excess = img_w - target_w
        axis = "width"
    elif img_w * doc_h < img_h * doc_w:
        target_h = round(img_w * doc_h / doc_w)
        excess = img_h - target_h
        axis = "height"
    else:
        return None, 0

    # After rounding the difference can be less than 1 pixel, so nothing to crop.
    if excess <= 0:
        return None, 0
    return axis, excess


def split_excess(excess, axis, side):
    """Split the pixels to remove between the first and second side.

    First side = left (width) or top (height),
    second side = right (width) or bottom (height).
    Returns (from_first, from_second).
    """
    if side in ("left", "top"):
        return excess, 0
    if side in ("right", "bottom"):
        return 0, excess
    if side == "center":
        bigger = (excess + 1) // 2  # "//" is integer division: 5 // 2 == 2
        smaller = excess - bigger
        if axis == "width":
            return bigger, smaller   # the extra pixel comes from the left
        return smaller, bigger       # the extra pixel comes from the bottom
    raise ValueError(f"Unknown crop side '{side}'")


def crop_box(img_w, img_h, doc_w, doc_h, crop_x="center", crop_y="center"):
    """Calculate the crop rectangle (left, top, right, bottom) in pixels.

    This is the same box format that Pillow's Image.crop() expects.
    crop_x is used when the photo is too wide, crop_y when it is too tall.
    """
    if crop_x not in CROP_X:
        raise ValueError(f"crop_x must be one of: {', '.join(CROP_X)}")
    if crop_y not in CROP_Y:
        raise ValueError(f"crop_y must be one of: {', '.join(CROP_Y)}")

    axis, excess = excess_pixels(img_w, img_h, doc_w, doc_h)
    if axis is None:
        return (0, 0, img_w, img_h)  # proportions already match

    if axis == "width":
        from_left, from_right = split_excess(excess, axis, crop_x)
        return (from_left, 0, img_w - from_right, img_h)
    from_top, from_bottom = split_excess(excess, axis, crop_y)
    return (0, from_top, img_w, img_h - from_bottom)


# ---------------------------------------------------------------------------
# A crop rectangle chosen by the user (e.g. dragged in the GIMP plug-in preview).
# A box is (left, top, right, bottom) in image pixels. While the user drags it,
# the values may have fractions; box_to_pixels() rounds them at the end.
# "ratio" is width / height of the document, e.g. 35 / 45.
# ---------------------------------------------------------------------------


def _clamp(value, lowest, highest):
    """Keep value between lowest and highest."""
    return max(lowest, min(value, highest))


def fit_box(center_x, center_y, width, ratio, img_w, img_h, min_width=1.0):
    """A box with the given center and width that lies fully inside the image.

    The height follows from the ratio. A box that is too big is made smaller
    (as big as the image allows), then the box is moved inside the image if needed.
    Used for moving the box and for making it bigger or smaller around its center.
    """
    max_width = min(img_w, img_h * ratio)
    width = _clamp(width, min(min_width, max_width), max_width)
    height = width / ratio
    left = _clamp(center_x - width / 2, 0, img_w - width)
    top = _clamp(center_y - height / 2, 0, img_h - height)
    return (left, top, left + width, top + height)


def largest_box(img_w, img_h, ratio):
    """The biggest box with this ratio, centered in the image (the starting box)."""
    return fit_box(img_w / 2, img_h / 2, img_w, ratio, img_w, img_h)


def resize_box(anchor_x, anchor_y, pointer_x, pointer_y, ratio, img_w, img_h,
               min_width=1.0):
    """A box stretched from a fixed corner (anchor) towards the mouse pointer.

    This is what happens when the user drags a corner: the opposite corner
    stays in place. The ratio is kept, so the size follows whichever direction
    the pointer moved further. The box never leaves the image.
    Returns None when there is no room for a box of at least min_width.
    """
    # +1 = the box grows to the right (or down), -1 = to the left (or up)
    step_x = 1 if pointer_x >= anchor_x else -1
    step_y = 1 if pointer_y >= anchor_y else -1
    room_x = img_w - anchor_x if step_x > 0 else anchor_x
    room_y = img_h - anchor_y if step_y > 0 else anchor_y

    width = max(abs(pointer_x - anchor_x), abs(pointer_y - anchor_y) * ratio, min_width)
    width = min(width, room_x, room_y * ratio)
    if width < min_width:
        return None
    height = width / ratio
    left = anchor_x if step_x > 0 else anchor_x - width
    top = anchor_y if step_y > 0 else anchor_y - height
    return (left, top, left + width, top + height)


def box_to_pixels(box, img_w, img_h):
    """Round a box to whole pixels inside the image: (left, top, width, height)."""
    left = _clamp(round(box[0]), 0, img_w - 1)
    top = _clamp(round(box[1]), 0, img_h - 1)
    right = _clamp(round(box[2]), left + 1, img_w)
    bottom = _clamp(round(box[3]), top + 1, img_h)
    return (left, top, right - left, bottom - top)


def region_is_valid(left, top, width, height, img_w, img_h):
    """True when the region lies fully inside the image and is not empty."""
    return (width > 0 and height > 0 and left >= 0 and top >= 0
            and left + width <= img_w and top + height <= img_h)
