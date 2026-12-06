"""Photo quality: resolution check and matching the size of several photos.

Pure math on pixel sizes: no Pillow and no GIMP.
"""

from core.units import MM_PER_INCH

# How to make several photos the same pixel size before putting them on a sheet:
#   smallest - scale the bigger photos down to the smallest one (same sharpness everywhere)
#   largest  - scale the smaller photos up to the largest one
#   none     - leave every photo as it is
SCALE_MODES = ("smallest", "largest", "none")


def effective_dpi(px_w, px_h, doc_w_mm, doc_h_mm):
    """How many pixels per inch the photo has when printed at the document size.

    E.g. a 413x531 px photo printed as 35x45 mm has about 300 DPI.
    We take the lower of the two directions, to be on the safe side.
    """
    dpi_x = px_w / (doc_w_mm / MM_PER_INCH)
    dpi_y = px_h / (doc_h_mm / MM_PER_INCH)
    return min(dpi_x, dpi_y)


def common_size(sizes, mode):
    """Pick one pixel size (w, h) for all photos, or None for mode "none".

    sizes - list of (width, height) of photos that already have
            the document's proportions
    """
    if mode not in SCALE_MODES:
        raise ValueError(f"Scale mode must be one of: {', '.join(SCALE_MODES)}")
    if mode == "none":
        return None
    # key=... tells min/max what to compare: here the area (width * height).
    if mode == "smallest":
        return min(sizes, key=lambda size: size[0] * size[1])
    return max(sizes, key=lambda size: size[0] * size[1])
