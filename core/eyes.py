"""Finding the eye centers and the mouth on a portrait photo (pure Python, see core/haar.py).

Steps:
1. Find the face on a small copy of the photo (160 px wide is plenty for that).
2. Look for the eyes only in the upper part of the face, at a size where an eye
   is about 25 px wide (that is what the eye cascade is trained for).
3. Take the strongest eye left of the face's middle and the strongest right of it,
   then move each center onto the darkest spot inside (the pupil).
4. When an eye is not found, guess it: from the other eye (mirrored over the
   middle of the face) or, with no eye at all, from the face's usual proportions.
5. Optionally find the mouth: below the eyes, on the face's middle line, the line
   between the closed lips is the darkest row (ID photos need a closed mouth).

Works for photos taken from the front, like ID photos. Closed eyes, dark glasses
or hair over the eyes can make it fail or guess.
"""

from dataclasses import dataclass
from pathlib import Path

from core import haar

# The cascade files are in models/ next to core/ (in the project and in the
# installed GIMP plug-in alike).
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
FACE_MODEL = "haarcascade_frontalface_default.xml"
EYE_MODEL = "haarcascade_eye.xml"

# Give find_eyes() a copy about this big (longer side): enough detail for the eyes,
# small enough for pure Python (a few seconds). Bigger photos: scale them first.
WORK_SIZE = 600

FACE_SEARCH_WIDTH = 160    # the photo is made this wide to look for the face
MIN_FACE = 0.2             # the face is at least this part of the photo's width/height
EYE_SEARCH_WIDTH = 120     # the face is made this wide to look for the eyes
# The part of the face box (as fractions of its width) where the eyes are looked for.
EYE_BAND_TOP = 0.15
EYE_BAND_BOTTOM = 0.6
# Where the eyes usually are in OpenCV's face box (fractions), used only when
# no eye is found.
GUESS_EYE_X = (0.3, 0.7)
GUESS_EYE_Y = 0.38

# The steps of find_eyes(), reported to its progress function (in English;
# the GIMP plug-in translates them). The guessing steps happen only when needed.
STEP_FACE = "Looking for the face"
STEP_EYES = "Looking for the eyes"
STEP_PUPILS = "Finding the pupils"
STEP_GUESS_ONE = "One eye not found: mirroring the other one"
STEP_GUESS_BOTH = "Eyes not found: guessing them from the face"
STEP_MOUTH = "Looking for the mouth"

# The mouth is looked for between these multiples of the expected distance
# from the eye line (the expected one comes from the template).
MOUTH_SEARCH = (0.75, 1.3)
# The lip line must be at least this much darker than the band around it (0-1).
MIN_MOUTH_CONTRAST = 0.08

_cascades = {}  # loaded once, reading the XML files takes a moment


def _cascade(name):
    if name not in _cascades:
        _cascades[name] = haar.Cascade(MODELS_DIR / name)
    return _cascades[name]


@dataclass
class EyesResult:
    """The eyes found on the photo, in the photo's pixels."""

    left: tuple    # (x, y) of the eye on the LEFT side of the picture
    right: tuple   # (x, y) of the eye on the right side of the picture
    face: tuple    # (x, y, width, height) of the face
    found: int     # how many eyes were really found: 2, 1 (one guessed) or 0 (guessed)
    mouth: float = None  # y of the line between the lips, None = not found / not looked for

    @property
    def distance(self):
        return ((self.right[0] - self.left[0]) ** 2
                + (self.right[1] - self.left[1]) ** 2) ** 0.5


def find_face(gray, width, height, progress=None):
    """The biggest face on the photo as (x, y, width, height), or None.

    progress - optional function called with the part done (0-1)
    """
    scale = min(1.0, FACE_SEARCH_WIDTH / width)
    small_w, small_h = max(1, round(width * scale)), max(1, round(height * scale))
    small = haar.resize_gray(gray, width, height, small_w, small_h) if scale < 1 else gray
    faces = haar.detect(_cascade(FACE_MODEL), small, small_w, small_h,
                        min_size=MIN_FACE * min(small_w, small_h), progress=progress)
    if not faces:
        return None
    x, y, w, h, _ = max(faces, key=lambda face: face[2])  # the biggest one
    return (x / scale, y / scale, w / scale, h / scale)


def find_eyes(gray, width, height, progress=None, mouth_distance=None):
    """Find both eye centers (and the mouth) on a grey photo. Returns an EyesResult,
    or None when there is no face at all.

    progress       - optional function progress(part_done, step): part_done goes
                     from 0 to 1, step is one of the STEP_... texts above
    mouth_distance - expected distance from the eye line down to the lips, as a
                     multiple of the eye distance (from the template, see
                     core/autofit.py); None = do not look for the mouth
    """
    def report(part, step):
        if progress:
            progress(part, step)

    # The face takes most of the time (0-70%), then the eyes (70-90%), the mouth last.
    report(0.0, STEP_FACE)
    face = find_face(gray, width, height,
                     progress=lambda part: report(0.7 * part, STEP_FACE))
    if face is None:
        return None
    face_x, face_y, face_w, face_h = face

    # The band of the face where the eyes are, cut out and scaled.
    left = max(0, round(face_x))
    top = max(0, round(face_y + EYE_BAND_TOP * face_w))
    band_w = min(width - left, round(face_w))
    band_h = min(height - top, round((EYE_BAND_BOTTOM - EYE_BAND_TOP) * face_w))
    scale = EYE_SEARCH_WIDTH / band_w
    small_w, small_h = EYE_SEARCH_WIDTH, max(1, round(band_h * scale))
    band = haar.crop_gray(gray, width, left, top, band_w, band_h)
    band = haar.resize_gray(band, band_w, band_h, small_w, small_h)
    report(0.7, STEP_EYES)
    candidates = haar.detect(_cascade(EYE_MODEL), band, small_w, small_h,
                             min_size=0.1 * small_w, max_size=0.42 * small_w,
                             progress=lambda part: report(0.7 + 0.18 * part, STEP_EYES))
    report(0.88, STEP_PUPILS)

    # The strongest candidate on each side of the face's middle.
    middle = small_w / 2
    sides = {"left": None, "right": None}
    for x, y, w, h, neighbors in candidates:  # the strongest come first
        side = "left" if x + w / 2 < middle else "right"
        if sides[side] is None:
            sides[side] = _pupil(band, small_w, (x, y, w, h))

    def to_photo(point):
        return (left + point[0] / scale, top + point[1] / scale)

    found = sum(1 for point in sides.values() if point is not None)
    center_x = face_x + face_w / 2
    if found == 2:
        left_eye, right_eye = to_photo(sides["left"]), to_photo(sides["right"])
    elif found == 1:
        report(0.89, STEP_GUESS_ONE)
        known = to_photo(sides["left"] or sides["right"])
        mirrored = (2 * center_x - known[0], known[1])
        left_eye, right_eye = sorted([known, mirrored])
    else:
        report(0.89, STEP_GUESS_BOTH)
        y = face_y + GUESS_EYE_Y * face_h
        left_eye = (face_x + GUESS_EYE_X[0] * face_w, y)
        right_eye = (face_x + GUESS_EYE_X[1] * face_w, y)
    mouth = None
    if mouth_distance:
        report(0.9, STEP_MOUTH)
        mouth = find_mouth(gray, width, height, left_eye, right_eye, mouth_distance)
        report(1.0, STEP_MOUTH)
    else:
        report(1.0, STEP_PUPILS if found == 2 else
               STEP_GUESS_ONE if found == 1 else STEP_GUESS_BOTH)
    return EyesResult(left_eye, right_eye, face, found, mouth)


def find_mouth(gray, width, height, left_eye, right_eye, expected):
    """The y of the line between the lips, or None when there is no clear one.

    expected - distance from the eye line to the lips as a multiple of the eye
               distance (e.g. 1.15)
    The band under the point between the eyes is searched row by row: each row's
    brightness is averaged over half the eye distance (around the middle of the
    mouth), so single dark spots do not count, and the darkest row wins.
    """
    distance = ((right_eye[0] - left_eye[0]) ** 2 + (right_eye[1] - left_eye[1]) ** 2) ** 0.5
    middle_x = (left_eye[0] + right_eye[0]) / 2
    eye_y = (left_eye[1] + right_eye[1]) / 2
    half = max(2, round(0.25 * distance))
    x0, x1 = max(0, round(middle_x - half)), min(width, round(middle_x + half))
    y0 = max(0, round(eye_y + MOUTH_SEARCH[0] * expected * distance))
    y1 = min(height, round(eye_y + MOUTH_SEARCH[1] * expected * distance))
    if y1 - y0 < 5 or x1 - x0 < 3:
        return None  # the band is outside the photo

    rows = [sum(gray[y * width + x0:y * width + x1]) / (x1 - x0) for y in range(y0, y1)]
    # Smooth a little over neighbouring rows (noise, JPEG blocks).
    reach = max(1, round(distance / 40))
    smooth = [sum(rows[max(0, i - reach):i + reach + 1])
              / len(rows[max(0, i - reach):i + reach + 1]) for i in range(len(rows))]
    darkest = min(range(len(smooth)), key=smooth.__getitem__)
    typical = sorted(smooth)[len(smooth) // 2]  # the median: the usual brightness here
    if typical <= 0 or (typical - smooth[darkest]) / typical < MIN_MOUTH_CONTRAST:
        return None  # nothing clearly darker: no visible lip line
    if darkest in (0, len(smooth) - 1):
        return None  # at the band's edge: probably a shadow from outside, not the lips
    # Smoothing makes a thin line a flat bottom a few rows wide: take the darkest
    # unsmoothed row in it.
    near = range(max(0, darkest - reach), min(len(rows), darkest + reach + 1))
    darkest = min(near, key=rows.__getitem__)
    return y0 + darkest + 0.5


def _pupil(gray, width, box):
    """The center of the iris inside an eye box: the darkest small square.

    The eye cascade's box also holds the eyebrow, eyelashes and skin. Single dark
    pixels are often eyelashes or the eyelid line; averaging over a square about
    the size of the iris makes thin lines fade and leaves the round dark iris.
    """
    x, y, w, h = box
    size = max(3, round(0.2 * w))  # about the iris
    # Where the square's top-left corner may go: the middle of the box
    # (the eyebrow is in its upper part).
    x0, x1 = x + round(0.25 * w), x + round(0.75 * w) - size
    y0, y1 = y + round(0.35 * h), y + round(0.85 * h) - size
    if x1 < x0 or y1 < y0:
        return (x + w / 2, y + h / 2)
    best = None
    for top in range(y0, y1 + 1):
        for left in range(x0, x1 + 1):
            total = 0
            for row in range(top, top + size):
                start = row * width + left
                total += sum(gray[start:start + size])
            if best is None or total < best[0]:
                best = (total, left, top)
    _, left, top = best
    return (left + size / 2, top + size / 2)
