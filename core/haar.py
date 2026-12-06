"""Finding faces and eyes with Haar cascades (the Viola-Jones method), in pure Python.

No OpenCV, no numpy: this has to run inside GIMP's own Python, which has neither.

How it works, in short:
- A "cascade" is a long list of simple tests trained on thousands of photos
  (the files in models/ come from OpenCV). Each test compares the brightness of
  a few rectangles in a small window, e.g. "the eye band is darker than the cheeks".
- A window (e.g. 24x24 px for a face) slides over the picture at many sizes.
  The tests are grouped in stages; a window that fails one stage is dropped at
  once, so most of the picture is rejected after a few cheap tests.
- Windows that pass all stages are "detections". A real face gives many of them
  close to each other, so nearby detections are merged; a lone one is noise.

The sum of pixels in any rectangle is read from an "integral image" with four
lookups, which makes every test equally fast, whatever its size.

Pictures are given as a flat list of grey values (0-255), row after row:
pixel (x, y) is gray[y * width + x].
"""

import math
import xml.etree.ElementTree as ElementTree

SCALE_STEP = 1.1      # each window size is 10% bigger than the previous one
GROUP_EPS = 0.2       # how close detections must be to count as the same object


class Cascade:
    """A trained cascade read from an OpenCV XML file (stump-based Haar only)."""

    def __init__(self, path):
        root = ElementTree.parse(path).getroot().find("cascade")
        if root is None or root.findtext("featureType").strip() != "HAAR":
            raise ValueError(f"Not a Haar cascade: {path}")
        self.width = int(root.findtext("width"))
        self.height = int(root.findtext("height"))

        # features[i] = list of rectangles (x, y, width, height, weight)
        self.features = []
        for feature in root.find("features"):
            if feature.findtext("tilted", "0").strip() == "1":
                raise ValueError(f"Tilted features are not supported: {path}")
            rects = []
            for rect in feature.find("rects"):
                x, y, w, h, weight = rect.text.split()
                rects.append((int(x), int(y), int(w), int(h), float(weight)))
            self.features.append(rects)

        # stages[i] = (stage threshold, [(feature index, threshold, left, right), ...])
        self.stages = []
        for stage in root.find("stages"):
            weak = []
            for classifier in stage.find("weakClassifiers"):
                nodes = classifier.findtext("internalNodes").split()
                leaves = classifier.findtext("leafValues").split()
                if len(nodes) != 4:
                    raise ValueError(f"Only stump-based cascades are supported: {path}")
                weak.append((int(nodes[2]), float(nodes[3]),
                             float(leaves[0]), float(leaves[1])))
            self.stages.append((float(stage.findtext("stageThreshold")), weak))


def integral_images(gray, width, height):
    """Integral images of the values and of their squares.

    S[(y) * (width + 1) + x] = sum of all pixels above and left of (x, y).
    They have one extra row and column of zeros, so no edge checks are needed.
    """
    stride = width + 1
    sums = [0] * (stride * (height + 1))
    squares = [0] * (stride * (height + 1))
    for y in range(height):
        row_sum = 0
        row_square = 0
        source = y * width
        above = y * stride + 1
        here = (y + 1) * stride + 1
        for x in range(width):
            value = gray[source + x]
            row_sum += value
            row_square += value * value
            sums[here + x] = sums[above + x] + row_sum
            squares[here + x] = squares[above + x] + row_square
    return sums, squares


def _scaled_features(cascade, scale, stride):
    """The features for windows `scale` times bigger than the cascade's own size.

    Each rectangle becomes (four corner offsets in the integral image, weight).
    The weights are divided by the window area, and the first rectangle's weight
    is set so that a flat (one colour) window gives 0: this is how OpenCV does it,
    so the trained thresholds mean the same here.
    """
    inner_w = round((cascade.width - 2) * scale)
    inner_h = round((cascade.height - 2) * scale)
    weight_scale = 1.0 / (inner_w * inner_h)
    scaled = []
    # How far right and down the rectangles reach: after rounding this can be
    # a pixel more than the window, and the window must hold them all.
    reach_x = round(cascade.width * scale)
    reach_y = round(cascade.height * scale)
    for rects in cascade.features:
        parts = []
        others = 0.0
        first_area = 1
        for index, (x, y, w, h, weight) in enumerate(rects):
            rx, ry = round(x * scale), round(y * scale)
            rw, rh = round(w * scale), round(h * scale)
            reach_x = max(reach_x, rx + rw)
            reach_y = max(reach_y, ry + rh)
            top_left = ry * stride + rx
            corners = (top_left, top_left + rw, top_left + rh * stride,
                       top_left + rh * stride + rw)
            weight = weight * weight_scale
            if index == 0:
                first_area = rw * rh
            else:
                others += weight * rw * rh
            parts.append([corners, weight])
        parts[0][1] = -others / first_area
        scaled.append([(c[0], c[1], c[2], c[3], w) for c, w in parts])
    return scaled, round(scale), inner_w, inner_h, weight_scale, reach_x, reach_y


def detect(cascade, gray, width, height, min_size, max_size=None, min_neighbors=3,
           integrals=None, progress=None):
    """Find objects (faces or eyes) in the picture.

    min_size, max_size - the smallest and biggest window width to try, in pixels
    min_neighbors      - how many overlapping detections an object needs
                         (more = fewer false finds, but may miss weak ones)
    integrals          - integral_images() of this picture, if already made
    progress           - a function called with the part done (0-1) after each
                         window size, e.g. to move a progress bar
    Returns a list of (x, y, width, height, neighbors), the strongest first.
    """
    sums, squares = integrals or integral_images(gray, width, height)
    stride = width + 1
    max_size = min(max_size or width, width, height * cascade.width / cascade.height)

    # All window sizes first, with how many windows each one has to check:
    # small windows fit in many more places, so they take most of the time.
    scales = []
    scale = max(1.0, min_size / cascade.width)
    while cascade.width * scale <= max_size:
        step = max(1, round(scale)) if scale > 2 else 2
        side = cascade.width * scale
        scales.append((scale, step, max(1, (width - side) // step * (height - side) // step)))
        scale *= SCALE_STEP
    total_work = sum(work for _, _, work in scales) or 1

    found = []
    done = 0
    for scale, step, work in scales:
        (features, border, inner_w, inner_h, inv_area,
         win_w, win_h) = _scaled_features(cascade, scale, stride)
        # Corner offsets of the inner part of the window (for the brightness spread).
        inner = border * stride + border
        inner_corners = (inner, inner + inner_w, inner + inner_h * stride,
                         inner + inner_h * stride + inner_w)
        for y in range(0, height - win_h + 1, step):
            row = y * stride
            for x in range(0, width - win_w + 1, step):
                offset = row + x
                a, b, c, d = (offset + corner for corner in inner_corners)
                mean = (sums[a] - sums[b] - sums[c] + sums[d]) * inv_area
                spread = (squares[a] - squares[b] - squares[c] + squares[d]) * inv_area
                spread -= mean * mean
                # How much the brightness varies in the window: tests are relative
                # to it, so a dark and a bright photo of the same face look the same.
                norm = math.sqrt(spread) if spread > 0 else 1.0
                if _passes(cascade.stages, features, sums, offset, norm):
                    found.append((x, y, win_w, win_h))
        done += work
        if progress:
            progress(done / total_work)
    return group_rectangles(found, min_neighbors)


def _passes(stages, features, sums, offset, norm):
    """True when the window at `offset` passes every stage of the cascade."""
    for stage_threshold, weak in stages:
        total = 0.0
        for feature_index, threshold, left, right in weak:
            value = 0.0
            for a, b, c, d, weight in features[feature_index]:
                value += weight * (sums[offset + a] - sums[offset + b]
                                   - sums[offset + c] + sums[offset + d])
            total += left if value < threshold * norm else right
        if total < stage_threshold:
            return False
    return True


def _similar(r1, r2):
    """True when two rectangles are nearly the same (like OpenCV's grouping)."""
    delta = GROUP_EPS * (min(r1[2], r2[2]) + min(r1[3], r2[3])) * 0.5
    return (abs(r1[0] - r2[0]) <= delta and abs(r1[1] - r2[1]) <= delta
            and abs(r1[0] + r1[2] - r2[0] - r2[2]) <= delta
            and abs(r1[1] + r1[3] - r2[1] - r2[3]) <= delta)


def group_rectangles(rects, min_neighbors):
    """Merge nearby detections; keep groups with more than min_neighbors members.

    Returns (x, y, width, height, neighbors) averaged over each group,
    the group with most members first.
    """
    # Union-find: every rectangle starts as its own group, similar ones are joined.
    parent = list(range(len(rects)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if _similar(rects[i], rects[j]):
                parent[root(i)] = root(j)

    groups = {}
    for i, rect in enumerate(rects):
        groups.setdefault(root(i), []).append(rect)
    result = []
    for members in groups.values():
        if len(members) <= min_neighbors:
            continue
        count = len(members)
        result.append(tuple(round(sum(r[k] for r in members) / count) for k in range(4))
                      + (count,))
    return sorted(result, key=lambda r: r[4], reverse=True)


def resize_gray(gray, width, height, new_width, new_height):
    """A smaller copy of a grey picture: each new pixel is the average of its area."""
    result = []
    x_edges = [x * width // new_width for x in range(new_width + 1)]
    for new_y in range(new_height):
        y0 = new_y * height // new_height
        y1 = max(y0 + 1, (new_y + 1) * height // new_height)
        for new_x in range(new_width):
            x0, x1 = x_edges[new_x], max(x_edges[new_x] + 1, x_edges[new_x + 1])
            total = 0
            for y in range(y0, y1):
                row = y * width
                total += sum(gray[row + x0:row + x1])
            result.append(total // ((y1 - y0) * (x1 - x0)))
    return result


def crop_gray(gray, width, left, top, crop_w, crop_h):
    """A rectangle cut out of a grey picture (must lie inside it)."""
    result = []
    for y in range(top, top + crop_h):
        start = y * width + left
        result.extend(gray[start:start + crop_w])
    return result
